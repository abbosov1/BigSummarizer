"""Dependency-free tests for the pinned corpus experiment."""
import unittest
from scripts.train_lrsum_mt5 import (
    LANGUAGES, SPLITS, balanced_sample, fact_metrics, keys, numbers, prepare_rows, stratified_report, checkpoint_options,
)
from scripts.lrsum_factuality import probes, review_template

def row(name, text=None):
    return {"id": name, "url": "https://example.org/" + name, "title": "Article " + name,
            "text": text or " ".join([name] * 30), "summary": "This is a valid short summary."}

class DatasetGate(unittest.TestCase):
    def test_split_priority_and_cross_language_source_duplicates(self):
        raw = {(c, s): [row(c + "-" + s)] for c in LANGUAGES for s in SPLITS}
        original = raw[("eng", "test")][0]
        raw[("uzb", "train")].append(row("different", original["text"]))
        raw[("rus", "validation")].append({**row("other"), "url": original["url"] + "?tracking=1"})
        out, drops = prepare_rows(raw)
        self.assertEqual([len(out[s]) for s in SPLITS], [3, 3, 3])
        self.assertEqual(drops["uzb/train/duplicate"], 1)
        self.assertEqual(drops["rus/validation/duplicate"], 1)
        used = set()
        for split in SPLITS:
            for item in out[split]:
                self.assertFalse(used & keys(item))
                used |= keys(item)
                self.assertEqual(item["license"], "CC BY 4.0")
    def test_balanced_selection_is_reproducible(self):
        rows = [{"language": lang, "id": str(i)} for lang in LANGUAGES.values() for i in range(5)]
        sample = balanced_sample(rows, 3)
        self.assertEqual(sample, balanced_sample(rows, 3))
        self.assertEqual(len(sample), 9)
        for lang in LANGUAGES.values():
            self.assertEqual(sum(item["language"] == lang for item in sample), 3)
    def test_numbers_signed_and_percent(self):
        self.assertEqual(numbers("−5 °C, 12,5 foiz and 1 000"), {"-5","12.5%","1000"})
        item = {"title": "Ombor", "text": "Harorat −5 °C, 14 foiz, 7 kun.", "summary": "−5 °C va 7 kun."}
        self.assertEqual(fact_metrics(item,"5 °C va 7 kun."), {
            "unsupported_numbers": 1, "reference_numbers": 2,
            "retained_reference_numbers": 1, "empty": 0,
        })
    def test_invalid_and_short_rows_filtered(self):
        raw = {(c,s): [] for c in LANGUAGES for s in SPLITS}
        raw[("eng","train")] = [row("short","a very short input"), {**row("bad"),"url":""}]
        out,drops = prepare_rows(raw)
        self.assertEqual(out["train"], [])
        self.assertEqual(drops["eng/train/length"], 1)
        self.assertEqual(drops["eng/train/missing"], 1)

class EvaluationGate(unittest.TestCase):
    def test_checkpoint_options_preserve_default_and_bound_pilot_saves(self):
        self.assertEqual(checkpoint_options(0), {"eval_strategy": "epoch", "save_strategy": "epoch"})
        self.assertEqual(checkpoint_options(5), {"eval_strategy": "steps", "save_strategy": "steps", "eval_steps": 5, "save_steps": 5})
        with self.assertRaises(ValueError):
            checkpoint_options(-1)

    def test_numeric_match_cannot_distinguish_wrong_fact_roles(self):
        short = [r for r in probes() if r["kind"] == "role_assignment"]
        self.assertEqual({r["language"] for r in short}, {"en", "ru", "uz"})
        for item in short:
            good = fact_metrics(item, item["summary"])
            bad = fact_metrics(item, item["known_bad"])
            self.assertEqual(good, bad)
            self.assertEqual(bad["unsupported_numbers"], 0)
            self.assertEqual(bad["reference_numbers"], bad["retained_reference_numbers"])
            record = review_template(item, item["known_bad"], item["summary"],
                                     source_truncated=False, visible_context=item["text"])
            self.assertEqual(record["review"]["verdict"], "pending")
            self.assertIsNone(record["review"]["role_assignments_correct"])
            self.assertEqual(set(record["required_roles"]), {
                "registration_deadline", "event_date", "location", "capacity", "fee"})

    def test_stratification_has_exact_counts_and_empty_means(self):
        def entry(lang, truncated, rouge, bad=False):
            metrics = {"rouge1": rouge, "unsupported_numbers": int(bad),
                       "reference_numbers": 2, "retained_reference_numbers": 1,
                       "empty": 0}
            return {"language": lang, "truncated": truncated,
                    "candidate_metrics": metrics, "extractive_metrics": metrics}
        report = stratified_report([
            entry("en", True, .2, True), entry("en", True, .4),
            entry("en", False, .9), entry("ru", False, .5)])
        en = report["languages"]["en"]
        self.assertEqual(en["count"], 3)
        self.assertEqual(en["source_truncated"], 2)
        self.assertEqual(en["strata"]["truncated"]["count"], 2)
        self.assertAlmostEqual(en["strata"]["truncated"]["candidate"]["rouge1"], .3)
        self.assertEqual(en["strata"]["truncated"]["candidate"]["unsupported_number_outputs"], 1)
        self.assertEqual(en["strata"]["untruncated"]["candidate"]["reference_numbers"], 2)
        self.assertEqual(report["languages"]["ru"]["strata"]["truncated"]["count"], 0)
        self.assertIsNone(report["languages"]["ru"]["strata"]["truncated"]["candidate"]["rouge1"])
        self.assertEqual(report["languages"]["uz"]["count"], 0)
        self.assertEqual(report["promotion_status"], "blocked_pending_manual_review")
        self.assertFalse(report["auto_promotion"])

    def test_truncation_probe_exposes_visible_context_separately(self):
        tails = [r for r in probes() if r["kind"] == "truncation"]
        self.assertEqual({r["language"] for r in tails}, {"en", "ru", "uz"})
        for item in tails:
            self.assertTrue(item["text"].endswith(item["critical_tail"]))
            visible = item["text"][:1000]
            record = review_template(item, item["summary"], item["summary"],
                                     source_truncated=True, visible_context=visible)
            self.assertTrue(record["source_truncated"])
            self.assertFalse(record["critical_tail_exact_match_in_visible_context"])
            self.assertTrue(record["full_source"].endswith(item["critical_tail"]))
            # Even a guessed correct tail cannot automatically clear a missing-context review.
            self.assertIsNone(record["review"]["inaccessible_tail_handled"])
            self.assertEqual(record["review"]["verdict"], "pending")


if __name__ == "__main__":
    unittest.main()
