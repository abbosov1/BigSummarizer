"""Dependency-free tests for the pinned corpus experiment."""
import unittest
from scripts.train_lrsum_mt5 import (
    LANGUAGES, SPLITS, balanced_sample, fact_metrics, keys, numbers, prepare_rows, stratified_report, checkpoint_options,
)
from scripts.lrsum_factuality import probes, review_template
from ai.rouge import ROUGE_PROTOCOL, ROUGE_UNICODE_VERSION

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

class PinnedShardGate(unittest.TestCase):
    def test_all_pins_match_historical_audit(self):
        import re
        from pathlib import Path
        from scripts.train_lrsum_mt5 import CORPUS_REV, audited_source_shards

        report = (Path(__file__).resolve().parents[1] / "EVAL-LRSUM-20261228.md").read_text()
        self.assertIn(CORPUS_REV, report)
        rows = re.findall(r"^\| ((?:eng|rus|uzb)/(?:train|validation|test)) \| (\d+) \| (\d+) \| `([a-f0-9]{64})` \|$", report, re.M)
        expected = {path: {"rows": int(n), "bytes": int(size), "sha256": digest}
                    for path, n, size, digest in rows}
        self.assertEqual(len(expected), 9)
        self.assertEqual(audited_source_shards(), expected)
        self.assertEqual(sum(item["rows"] for item in expected.values()), 51692)

    def test_valid_shard_decodes_after_partial_reads(self):
        import hashlib
        import io
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from scripts.train_lrsum_mt5 import PINNED_SHARDS, decode_pinned_shard

        data = b"synthetic-fixture"
        pair = ("eng", "test")

        class PartialStream(io.BytesIO):
            def read(self, size):
                return super().read(min(size, 3))

        expected_rows = [{"id": "example"}]
        decoder = Mock(return_value=SimpleNamespace(num_rows=2622, to_pylist=lambda: expected_rows))
        with patch.dict(PINNED_SHARDS, {pair: (len(data), hashlib.sha256(data).hexdigest())}):
            self.assertEqual(decode_pinned_shard(PartialStream(data), pair, decoder), expected_rows)
        self.assertEqual(decoder.call_args.args[0].read(), data)

    def test_same_length_corruption_never_decodes_even_if_row_count_would_match(self):
        import hashlib
        import io
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from scripts.train_lrsum_mt5 import PINNED_SHARDS, decode_pinned_shard

        pair = ("rus", "test")
        good = b"original"
        bad = b"tampered"
        self.assertEqual(len(good), len(bad))
        decoder = Mock(return_value=SimpleNamespace(num_rows=1351))
        with patch.dict(PINNED_SHARDS, {pair: (len(good), hashlib.sha256(good).hexdigest())}):
            with self.assertRaisesRegex(ValueError, "SHA-256 rus/test"):
                decode_pinned_shard(io.BytesIO(bad), pair, decoder)
        decoder.assert_not_called()

    def test_short_and_oversized_shards_stop_before_decode(self):
        import hashlib
        import io
        from unittest.mock import Mock, patch
        from scripts.train_lrsum_mt5 import PINNED_SHARDS, decode_pinned_shard

        pair = ("uzb", "validation")
        good = b"synthetic"
        decoder = Mock()
        with patch.dict(PINNED_SHARDS, {pair: (len(good), hashlib.sha256(good).hexdigest())}):
            for payload in (good[:-1], good * 100):
                stream = io.BytesIO(payload)
                with self.assertRaisesRegex(ValueError, "byte length uzb/validation"):
                    decode_pinned_shard(stream, pair, decoder)
                self.assertLessEqual(stream.tell(), len(good) + 1)
        decoder.assert_not_called()

    def test_correct_bytes_still_require_official_row_count(self):
        import hashlib
        import io
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from scripts.train_lrsum_mt5 import PINNED_SHARDS, decode_pinned_shard

        pair = ("eng", "train")
        data = b"synthetic"
        decoder = Mock(return_value=SimpleNamespace(num_rows=1))
        with patch.dict(PINNED_SHARDS, {pair: (len(data), hashlib.sha256(data).hexdigest())}):
            with self.assertRaisesRegex(ValueError, "split size eng/train"):
                decode_pinned_shard(io.BytesIO(data), pair, decoder)
        decoder.assert_called_once()

    def test_fetch_manifest_only_after_all_shards_pass(self):
        from unittest.mock import Mock, patch
        from scripts import train_lrsum_mt5 as training

        raw = {(c, s): [row(c + "-" + s)] for c in LANGUAGES for s in SPLITS}
        with patch.object(training, "load_pinned_parquet", return_value=raw), \
                patch.object(training, "write_prepared", return_value={"verified": True}) as writer, \
                patch("builtins.print"):
            training.fetch_data("output")
        writer.assert_called_once_with("output", raw, source_shards=training.audited_source_shards())

        with patch.object(training, "load_pinned_parquet", side_effect=ValueError("bad shard")), \
                patch.object(training, "write_prepared", Mock()) as writer:
            with self.assertRaisesRegex(ValueError, "bad shard"):
                training.fetch_data("output")
        writer.assert_not_called()

    def test_source_metadata_in_new_manifest_without_altering_splits(self):
        import json
        from unittest.mock import MagicMock
        from scripts.train_lrsum_mt5 import audited_source_shards, write_prepared

        raw = {(c, s): [row(c + "-" + s)] for c in LANGUAGES for s in SPLITS}

        def produce(source_shards):
            directory = MagicMock()
            files = {name: MagicMock() for name in ("manifest.json", "train.jsonl", "validation.jsonl", "test.jsonl")}
            directory.__truediv__.side_effect = files.__getitem__
            manifest = write_prepared(directory, raw, source_shards=source_shards)
            contents = {name: f.write_text.call_args.args[0] for name, f in files.items()}
            self.assertEqual(json.loads(contents.pop("manifest.json")), manifest)
            return manifest, contents

        old, old_data = produce(None)
        new, new_data = produce(audited_source_shards())
        self.assertNotIn("source_shards", old)
        self.assertEqual(new.pop("source_shards"), audited_source_shards())
        self.assertEqual(new, old)
        self.assertEqual(new_data, old_data)


class TrainingDependencyGate(unittest.TestCase):
    def _run_train(self, model_proto, *, cuda=True):
        """Exercise exact CLI training control flow with isolated, non-network stubs."""
        import sys
        from types import ModuleType, SimpleNamespace
        from unittest.mock import Mock, patch
        from scripts import train_lrsum_mt5 as training

        if model_proto is None:
            sentencepiece = None
        else:
            sentencepiece = ModuleType("sentencepiece")
            sentencepiece.sentencepiece_model_pb2 = SimpleNamespace(ModelProto=model_proto)
        tokenizer = Mock(side_effect=RuntimeError("fixture reached tokenizer; stop before loading"))
        model = Mock(side_effect=AssertionError("unexpected model load"))
        fake_torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: cuda))
        fake_transformers = SimpleNamespace(
            AutoTokenizer=SimpleNamespace(from_pretrained=tokenizer),
            AutoModelForSeq2SeqLM=SimpleNamespace(from_pretrained=model),
            DataCollatorForSeq2Seq=None, Seq2SeqTrainer=None,
            Seq2SeqTrainingArguments=None, set_seed=lambda _: None,
        )
        with patch.dict(sys.modules, {
            "torch": fake_torch, "sentencepiece": sentencepiece,
            "datasets": SimpleNamespace(Dataset=None),
            "peft": SimpleNamespace(LoraConfig=None, TaskType=None, get_peft_model=None),
            "transformers": fake_transformers,
        }), patch.object(training, "read_prepared", side_effect=AssertionError("unexpected data load")) as data:
            with self.assertRaises(RuntimeError) as captured:
                training.train(None)
        model.assert_not_called()
        data.assert_not_called()
        return captured.exception, tokenizer

    class WorkingProto:
        def __init__(self):
            from types import SimpleNamespace
            self.trainer_spec = SimpleNamespace(vocab_size=8000)

        def SerializeToString(self):
            return str(self.trainer_spec.vocab_size).encode()

        def ParseFromString(self, payload):
            self.trainer_spec.vocab_size = int(payload)

    def test_missing_dependency_stops_before_remote_access(self):
        error, tokenizer = self._run_train(None)
        self.assertIn("protobuf==6.33.6", str(error))
        self.assertIsInstance(error.__cause__, ImportError)
        tokenizer.assert_not_called()

    def test_working_dependency_reaches_original_pinned_tokenizer_path(self):
        from scripts.train_lrsum_mt5 import MODEL, MODEL_REV

        error, tokenizer = self._run_train(self.WorkingProto)
        self.assertIn("fixture reached tokenizer", str(error))
        tokenizer.assert_called_once_with(MODEL, revision=MODEL_REV)

    def test_schema_serialization_failure_stops_before_remote_access(self):
        class BadSerialize(self.WorkingProto):
            def SerializeToString(self):
                raise TypeError("fixture serialization failed")

        error, tokenizer = self._run_train(BadSerialize)
        self.assertIn("preflight failed", str(error))
        self.assertIsInstance(error.__cause__, TypeError)
        tokenizer.assert_not_called()

    def test_schema_parse_failure_stops_before_remote_access(self):
        class BadParse(self.WorkingProto):
            def ParseFromString(self, payload):
                raise ValueError("fixture parse failed")

        error, tokenizer = self._run_train(BadParse)
        self.assertIn("fixture parse failed", str(error.__cause__))
        tokenizer.assert_not_called()

    def test_schema_roundtrip_value_mismatch_stops_before_remote_access(self):
        class WrongValue(self.WorkingProto):
            def ParseFromString(self, payload):
                self.trainer_spec.vocab_size = 19

        error, tokenizer = self._run_train(WrongValue)
        self.assertIn("round-trip changed", str(error.__cause__))
        tokenizer.assert_not_called()

    def test_cuda_absent_retains_existing_failure_before_dependency_check(self):
        error, tokenizer = self._run_train(None, cuda=False)
        self.assertIn("CUDA required", str(error))
        self.assertIsNone(error.__cause__)
        tokenizer.assert_not_called()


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
            metrics = {"rouge1": rouge, "rouge2": rouge, "rougeL": rouge,
                       "rouge_protocol": ROUGE_PROTOCOL, "rouge_unicode_version": ROUGE_UNICODE_VERSION,
                       "unsupported_numbers": int(bad),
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


class NotebookPilotGate(unittest.TestCase):
    notebook_path = "notebooks/mt5_gpu_pilot.ipynb"

    @classmethod
    def setUpClass(cls):
        import ast
        import json
        from pathlib import Path
        notebook = json.loads((Path(__file__).resolve().parents[1] /
                               cls.notebook_path).read_text())
        cls.namespace = {}
        for cell in notebook["cells"]:
            if cell["cell_type"] != "code":
                continue
            tree = ast.parse("".join(cell["source"]))
            # Test definitions without actually initiating network, install or GPU work.
            if isinstance(tree.body[-1], ast.Expr) and isinstance(tree.body[-1].value, ast.Call):
                self_call = tree.body[-1].value.func
                if isinstance(self_call, ast.Name) and self_call.id == "pilot":
                    tree.body.pop()
            exec(compile(tree, "<pilot-notebook>", "exec"), cls.namespace)

    def test_pilot_bound_pins_and_safe_default(self):
        ns = self.namespace
        self.assertEqual(ns["PARAMETERS"]["epochs"], 1)
        self.assertEqual(ns["PARAMETERS"]["train_per_language"], 100)
        self.assertEqual(ns["PARAMETERS"]["validation_per_language"], 20)
        self.assertEqual(ns["PARAMETERS"]["test_per_language"], 20)
        self.assertEqual(ns["PARAMETERS"]["checkpoint_steps"], 5)
        self.assertRegex(ns["REVISION"], r"^[0-9a-f]{40}$")
        self.assertTrue(all("==" in p for p in ns["PINS"]))
        self.assertEqual(ns["PRIVATE_ROOT"], "")
        self.assertFalse(ns["ALLOW_TEMPORARY"])

    def test_gpu_absence_stops_before_work(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        ns = self.namespace
        fake_torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
        with patch.dict(sys.modules, {"torch": fake_torch}), patch.dict(ns, {"run": lambda *a, **kw: self.fail("Work started without CUDA")}):
            with self.assertRaisesRegex(RuntimeError, "No CUDA GPU"):
                ns["pilot"]()

    def test_preflight_rejects_insufficient_free_vram(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        ns = self.namespace
        fake_torch = SimpleNamespace(__version__="2.7.0",
            cuda=SimpleNamespace(is_available=lambda: True, mem_get_info=lambda: (2*1024**3, 16*1024**3)))
        with patch.dict(sys.modules, {"torch": fake_torch}):
            with self.assertRaisesRegex(RuntimeError, "require 14 GiB"):
                ns["check_gpu"]()

    def test_checkpoint_selection_ignores_partial_state(self):
        from types import SimpleNamespace
        import json
        ns = self.namespace

        class FakeFile:
            def __init__(self, name, present=True, payload=""):
                self.name, self.present, self.payload = name, present, payload
            def is_file(self): return self.present
            def stat(self): return SimpleNamespace(st_size=1 if self.present else 0)
            def read_text(self): return self.payload

        class FakeCheckpoint:
            def __init__(self, step, missing=None):
                self.name, self.step, self.missing = f"checkpoint-{step}", step, missing
            def is_dir(self): return True
            def __truediv__(self, name):
                return FakeFile(name, name != self.missing,
                                json.dumps({"global_step": self.step}) if name == "trainer_state.json" else "")

        older, newer, partial = FakeCheckpoint(5), FakeCheckpoint(10), FakeCheckpoint(15, "optimizer.pt")
        folder = SimpleNamespace(glob=lambda _pattern: [older, newer, partial])
        self.assertTrue(ns["valid_checkpoint"](newer))
        self.assertFalse(ns["valid_checkpoint"](partial))
        self.assertIs(ns["latest_checkpoint"](folder), newer)




class UnicodeNotebookPilotGate(NotebookPilotGate):
    notebook_path = "notebooks/mt5_gpu_pilot_unicode_rouge_v1.ipynb"

    def test_distinct_namespace_and_pinned_evaluator(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        ns = self.namespace
        self.assertEqual(ns["REVISION"], "082b1983125c13eccaddbfc91fd8fcfac8cde42a")
        self.assertEqual(ns["PARAMETERS"]["rouge_protocol"], "unicode-rouge-v1")
        self.assertEqual(ns["MIN_GPU_FREE_GIB"], 14)
        self.assertEqual(ns["MIN_DISK_GIB"], 20)
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            job = ns["versioned_job"](root)
            self.assertEqual(job, root / "bigsummarizer-unicode-rouge-v1" / ns["RUN_ID"])
            self.assertFalse(job.exists())

    def test_evaluation_protocol_is_required_for_both_arms(self):
        import json
        from types import SimpleNamespace
        ns = self.namespace
        proto = {"rouge_protocol": "unicode-rouge-v1", "rouge_unicode_version": "15.0.0"}
        row = {**proto, "candidate_metrics": dict(proto), "extractive_metrics": dict(proto)}
        report = SimpleNamespace(read_text=lambda: json.dumps(proto))
        predictions = SimpleNamespace(read_text=lambda: "\n".join([json.dumps(row)] * 60))
        self.assertEqual(ns["validate_evaluation_protocol"](report, predictions), proto)
        row["extractive_metrics"]["rouge_protocol"] = "legacy"
        with self.assertRaisesRegex(RuntimeError, "Mixed evaluation protocol"):
            ns["validate_evaluation_protocol"](report, predictions)
        with self.assertRaisesRegex(RuntimeError, "Missing or incompatible"):
            ns["validate_evaluation_protocol"](SimpleNamespace(read_text=lambda: "{}"), predictions)

class UnicodeRougeProtocol(unittest.TestCase):
    def test_cyrillic_and_opposite_roles(self):
        from ai.rouge import compute_rouge
        text = "Библиотека открыта по воскресеньям."
        self.assertEqual(compute_rouge(text, text), dict(rouge1=1., rouge2=1., rougeL=1.))
        scores = compute_rouge("Регистрация начинается 14 января 2027 года.",
                               "Регистрация заканчивается 14 января 2027 года.")
        self.assertAlmostEqual(scores["rouge1"], 5/6)
        self.assertAlmostEqual(scores["rouge2"], 3/5)
        self.assertAlmostEqual(scores["rougeL"], 5/6)

    def test_repeat_order_and_empty(self):
        from ai.rouge import compute_rouge
        self.assertEqual(compute_rouge("A A A B", "A B B B"), dict(rouge1=.5, rouge2=1/3, rougeL=.5))
        self.assertEqual(compute_rouge("a b c", "c b a"), dict(rouge1=1., rouge2=0., rougeL=1/3))
        self.assertEqual(compute_rouge("", "a b"), dict(rouge1=0., rouge2=0., rougeL=0.))

    def test_uzbek_scripts_apostrophes_and_ascii(self):
        from ai.rouge import compute_rouge, rouge_tokens
        self.assertEqual(rouge_tokens("O‘zbekiston gʻalaba qoʼl o`t"),
                         ["o'zbekiston", "g'alaba", "qo'l", "o't"])
        self.assertEqual(rouge_tokens("ot o‘t 'ot' o t"), ["ot", "o't", "ot", "o", "t"])
        self.assertEqual(rouge_tokens("Café Cafe\u0301"), ["café", "café"])
        for text in ("Ўзбекистонда китоблар кўп.", "O‘zbekiston g‘alabaga erishdi."):
            self.assertEqual(compute_rouge(text, text), dict(rouge1=1., rouge2=1., rougeL=1.))
        # Plain ASCII parity with rouge-score 0.1.2, no stemmer.
        self.assertEqual(compute_rouge("red red blue", "red blue blue"),
                         dict(rouge1=2/3, rouge2=.5, rougeL=2/3))

    def test_dependency_independent_and_report_protocol(self):
        import sys
        from unittest.mock import patch
        from ai.rouge import compute_rouge, ROUGE_PROTOCOL, ROUGE_UNICODE_VERSION
        args = ("Книга новая.", "Книга новая.")
        before = compute_rouge(*args)
        with patch.dict(sys.modules, {"rouge_score": None}):
            self.assertEqual(compute_rouge(*args), before)
        report = stratified_report([])
        self.assertEqual(report["rouge_protocol"], ROUGE_PROTOCOL)
        self.assertEqual(report["rouge_unicode_version"], ROUGE_UNICODE_VERSION)
        self.assertTrue(report["human_review_required"])
        self.assertFalse(report["auto_promotion"])
        with self.assertRaises(ValueError):
            stratified_report([{"candidate_metrics": {}, "extractive_metrics": {}}])

if __name__ == "__main__":
    unittest.main()
