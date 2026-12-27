"""Dependency-free tests for the pinned corpus experiment."""
import unittest
from scripts.train_lrsum_mt5 import (
    LANGUAGES, SPLITS, balanced_sample, fact_metrics, keys, numbers, prepare_rows,
)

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

if __name__ == "__main__":
    unittest.main()
