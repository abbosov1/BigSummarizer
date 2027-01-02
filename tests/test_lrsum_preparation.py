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
        from unittest.mock import MagicMock, Mock, patch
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
            Seq2SeqTrainingArguments=Mock(return_value=SimpleNamespace(device='cuda:0', n_gpu=1, world_size=1, parallel_mode=SimpleNamespace(value='not_parallel'), bf16=False, fp16=False)), set_seed=lambda _: None,
        )
        data_path = MagicMock()
        (data_path / "manifest.json").read_text.return_value = "{}"
        args = SimpleNamespace(output="fixture", data=data_path, train_per_language=1,
                               validation_per_language=1, source_tokens=768, target_tokens=128,
                               epochs=1, checkpoint_steps=5)
        fixture_rows = [{"language": lang} for lang in LANGUAGES.values()]
        with patch.dict("os.environ", {}, clear=True), patch.dict(sys.modules, {
            "torch": fake_torch, "sentencepiece": sentencepiece,
            "datasets": SimpleNamespace(Dataset=None),
            "peft": SimpleNamespace(LoraConfig=None, TaskType=None, get_peft_model=None),
            "transformers": fake_transformers,
        }), patch.object(training, "training_precision_profile", return_value={"mixed_precision": "no", "bf16": False}), \
                patch.object(training, "validate_training_output", return_value=(None, None, None)), \
                patch.object(training, "read_prepared", return_value=fixture_rows) as data:
            with self.assertRaises(RuntimeError) as captured:
                training.train(args)
        model.assert_not_called()
        if model_proto is self.WorkingProto and cuda:
            self.assertEqual(data.call_count, 2)  # New CLI validates local prepared splits before remote tokenizer access.
        else:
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


class TrainingPrecisionGate(unittest.TestCase):
    def _fixture(self, *, native=True, major=8, device_count=1, runtime="12.4", hip=None,
                 torch_version="2.6.0+cu124", cuda=True, distributed=False, env=None,
                 resume=False, existing_profile=None, omit_profile=False, outside=False, symlink=False,
                 unknown=False, config_override=None, effective_override=None, bad_manifest=False):
        """Drive the real CLI train function against in-memory path/device/model stubs."""
        import json
        import sys
        from pathlib import PurePosixPath
        from types import SimpleNamespace as NS
        from unittest.mock import MagicMock, Mock, patch
        from scripts import train_lrsum_mt5 as training

        native_api = Mock(side_effect=lambda **kw: native if kw == {"including_emulation": False} else True)
        fake_torch = NS(__version__=torch_version, version=NS(cuda=runtime, hip=hip),
                        distributed=NS(is_initialized=lambda: distributed),
                        cuda=NS(is_available=lambda: cuda, device_count=lambda: device_count,
                                current_device=lambda: 0,
                                get_device_properties=lambda _: NS(name="fixture GPU", major=major, minor=0,
                                                                    total_memory=16 * 1024**3),
                                is_bf16_supported=native_api))
        expected_profile = {"policy": "single-nvidia-native-bf16-v1", "device_index": 0, "device_count": 1,
                            "device_name": "fixture GPU", "compute_capability": [major, 0],
                            "total_memory_bytes": 16 * 1024**3, "cuda_runtime": runtime,
                            "torch_version": torch_version, "mixed_precision": "bf16" if native else "no",
                            "bf16": native, "fp16": False}
        manifest = {"fixture": True}
        rows = [{"language": lang, "title": "fixture", "text": "source", "summary": "summary"}
                for lang in LANGUAGES.values()]
        experiment = {"model": training.MODEL, "model_revision": training.MODEL_REV,
                      "dataset_revision": training.CORPUS_REV, "train_count": 3, "validation_count": 3,
                      "source_tokens": 768, "target_tokens": 128, "epochs": 1, "checkpoint_steps": 5,
                      "seed": training.SEED, "data_manifest": {"fixture": False} if bad_manifest else manifest}
        if not omit_profile:
            experiment["precision_profile"] = expected_profile if existing_profile is None else existing_profile

        output = MagicMock()
        output.__str__.return_value = "/output"
        output.exists.return_value = resume or unknown
        output.is_dir.return_value = True
        output.is_symlink.return_value = False
        output.iterdir.return_value = [object()] if unknown else []
        output.resolve.return_value = PurePosixPath("/output")
        metadata = MagicMock()
        metadata.is_symlink.return_value = False
        metadata.is_file.return_value = resume
        metadata.read_text.return_value = json.dumps(experiment)
        saved = []
        metadata.open.return_value.__enter__.return_value.write.side_effect = saved.append
        output.__truediv__.side_effect = lambda name: metadata if name == "experiment.json" else "/output/adapter"
        checkpoint = MagicMock()
        checkpoint.name = "checkpoint-5"
        checkpoint.is_symlink.return_value = symlink
        checkpoint.is_dir.return_value = True
        checkpoint.resolve.return_value = PurePosixPath("/outside/checkpoint-5" if outside else "/output/checkpoint-5")
        data_path = MagicMock()
        (data_path / "manifest.json").read_text.return_value = json.dumps(manifest)
        args = NS(output=output, data=data_path, resume="/output/checkpoint-5" if resume else None,
                  train_per_language=1, validation_per_language=1, source_tokens=768,
                  target_tokens=128, epochs=1, checkpoint_steps=5)

        tokenizer = MagicMock(return_value={"input_ids": [[1],[2],[3]]})
        model = MagicMock()
        load_tokenizer = Mock(return_value=tokenizer)
        load_model = Mock(return_value=model)
        mode = expected_profile["mixed_precision"]
        def make_config(**kwargs):
            import os
            # Emulate pinned TrainingArguments env selection, not GPU behavior.
            os.environ["ACCELERATE_MIXED_PRECISION"] = "bf16" if kwargs["bf16"] else os.environ.get("ACCELERATE_MIXED_PRECISION", "no")
            return NS(**{**dict(device="cuda:0", n_gpu=1, world_size=1, parallel_mode=NS(value="not_parallel"),
                                bf16=kwargs["bf16"], fp16=kwargs["fp16"]),
                         **(config_override or {})})
        config_factory = Mock(side_effect=make_config)
        trainer = MagicMock()
        trainer.accelerator = NS(**{**dict(device=NS(type="cuda", index=0), num_processes=1,
                                           mixed_precision=mode, distributed_type=NS(value="NO")), **(effective_override or {})})
        fake_transformers = NS(AutoTokenizer=NS(from_pretrained=load_tokenizer),
                               AutoModelForSeq2SeqLM=NS(from_pretrained=load_model),
                               DataCollatorForSeq2Seq=Mock(), Seq2SeqTrainer=Mock(return_value=trainer),
                               Seq2SeqTrainingArguments=config_factory, set_seed=Mock())
        fake_peft = NS(LoraConfig=Mock(), TaskType=NS(SEQ_2_SEQ_LM="fixture"), get_peft_model=Mock(return_value=model))
        error = None
        with patch.dict("os.environ", env or {}, clear=True), patch.dict(sys.modules, {
            "torch": fake_torch, "transformers": fake_transformers, "peft": fake_peft,
            "datasets": NS(Dataset=NS(from_dict=Mock())),
        }), patch.object(training, "verify_sentencepiece_protobuf"), \
                patch.object(training, "Path", return_value=checkpoint), \
                patch.object(training, "read_prepared", return_value=rows) as read_data, patch("builtins.print"):
            try:
                training.train(args)
            except (RuntimeError, ValueError) as caught:
                error = caught
        return NS(error=error, profile=expected_profile, native_api=native_api, config=config_factory,
                  tokenizer=load_tokenizer, model=load_model, trainer=trainer, metadata=metadata,
                  saved=saved, read_data=read_data)

    def _rejected_early(self, case, message):
        self.assertIsNotNone(case.error)
        self.assertIn(message, str(case.error))
        case.read_data.assert_not_called()
        case.tokenizer.assert_not_called()
        case.model.assert_not_called()
        case.trainer.train.assert_not_called()
        case.metadata.open.assert_not_called()

    def test_native_bf16_fresh_profile_and_matching_resume(self):
        import json
        fresh = self._fixture()
        self.assertIsNone(fresh.error)
        fresh.native_api.assert_called_once_with(including_emulation=False)
        self.assertTrue(fresh.config.call_args.kwargs["bf16"])
        self.assertFalse(fresh.config.call_args.kwargs["fp16"])
        self.assertEqual(json.loads("".join(fresh.saved))["precision_profile"], fresh.profile)
        fresh.metadata.open.assert_called_once_with("x", encoding="utf-8")
        fresh.trainer.train.assert_called_once_with(resume_from_checkpoint=None)
        resumed = self._fixture(resume=True, existing_profile=fresh.profile)
        self.assertIsNone(resumed.error)
        resumed.trainer.train.assert_called_once_with(resume_from_checkpoint="/output/checkpoint-5")
        resumed.metadata.open.assert_not_called()

    def test_pre_ampere_uses_fp32_even_if_default_api_would_report_emulation(self):
        case = self._fixture(native=False, major=7)
        self.assertIsNone(case.error)
        case.native_api.assert_called_once_with(including_emulation=False)
        self.assertFalse(case.config.call_args.kwargs["bf16"])
        self.assertFalse(case.config.call_args.kwargs["fp16"])
        self.assertEqual(case.profile["mixed_precision"], "no")

    def test_bf16_fp32_drift_rejected_both_directions(self):
        for native in (True, False):
            old = self._fixture(native=not native).profile
            self._rejected_early(self._fixture(native=native, resume=True, existing_profile=old), "mismatched precision profile")

    def test_legacy_and_hardware_change_rejected(self):
        self._rejected_early(self._fixture(resume=True, omit_profile=True), "Legacy or mismatched")
        old = self._fixture().profile
        for key, value in (("torch_version", "2.7.0"), ("total_memory_bytes", 8 * 1024**3),
                           ("device_name", "different GPU"), ("compute_capability", [9, 0])):
            self._rejected_early(self._fixture(resume=True, existing_profile={**old, key: value}), "mismatched precision profile")

    def test_cross_run_symlink_and_unknown_output_rejected(self):
        self._rejected_early(self._fixture(resume=True, outside=True), "direct checkpoint-N child")
        self._rejected_early(self._fixture(resume=True, symlink=True), "direct checkpoint-N child")
        self._rejected_early(self._fixture(unknown=True), "fresh empty output directory")

    def test_unsupported_runtime_device_and_distributed_environment_rejected(self):
        cases = [
            ({"cuda": False}, "CUDA required"), ({"torch_version": "2.11.0"}, "Unsupported PyTorch"),
            ({"hip": "6.3", "runtime": None}, "NVIDIA CUDA"), ({"device_count": 2}, "exactly one"),
            ({"distributed": True}, "Distributed training"), ({"env": {"LOCAL_RANK": "0"}}, "single-process"),
            ({"env": {"WORLD_SIZE": "2"}}, "Distributed environment"),
            ({"env": {"ACCELERATE_USE_CPU": "true"}}, "backend override"),
            ({"env": {"ACCELERATE_TORCH_DEVICE": "cpu"}}, "Conflicting ACCELERATE_TORCH_DEVICE"),
        ]
        for kwargs, message in cases:
            with self.subTest(kwargs=kwargs):
                self._rejected_early(self._fixture(**kwargs), message)

    def test_conflicting_inherited_mixed_precision_rejected(self):
        for mode in ("fp16", "bf16", "fp8"):
            self._rejected_early(self._fixture(native=False, env={"ACCELERATE_MIXED_PRECISION": mode}),
                                 "Conflicting ACCELERATE_MIXED_PRECISION")
        self._rejected_early(self._fixture(env={"ACCELERATE_MIXED_PRECISION": "fp16"}), "Conflicting ACCELERATE_MIXED_PRECISION")

    def test_configured_and_effective_precision_checks(self):
        from types import SimpleNamespace as NS
        for overrides in ({"device": "cpu"}, {"world_size": 2}, {"fp16": True}, {"bf16": False},
                              {"parallel_mode": NS(value="distributed")}):
            case = self._fixture(config_override=overrides)
            self.assertIn("TrainingArguments device/precision", str(case.error))
            case.tokenizer.assert_not_called()
            case.model.assert_not_called()
            case.trainer.train.assert_not_called()
        for overrides in ({"mixed_precision": "fp16"}, {"num_processes": 2}, {"distributed_type": NS(value="DEEPSPEED")}):
            case = self._fixture(effective_override=overrides)
            self.assertIn("Accelerator effective", str(case.error))
            case.trainer.train.assert_not_called()
            case.metadata.open.assert_not_called()

    def test_full_resume_manifest_checked_before_model_load(self):
        case = self._fixture(resume=True, bad_manifest=True)
        self.assertIn("Resume configuration or corpus manifest changed", str(case.error))
        case.tokenizer.assert_not_called()
        case.model.assert_not_called()
        case.trainer.train.assert_not_called()
        case.metadata.open.assert_not_called()


    def test_native_checkpoint_paths_preserve_existing_bytes(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from scripts.train_lrsum_mt5 import validate_training_output

        profile = {"policy": "fixture"}
        with TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            out.mkdir()
            checkpoint = out / "checkpoint-5"
            checkpoint.mkdir()
            meta = out / "experiment.json"
            old = json.dumps({"precision_profile": profile}, indent=3)
            meta.write_text(old)
            args = SimpleNamespace(output=out, resume=str(checkpoint))
            self.assertEqual(validate_training_output(args, profile)[2], str(checkpoint.resolve()))
            self.assertEqual(meta.read_text(), old)
            outside = root / "checkpoint-5"
            outside.mkdir()
            args.resume = str(outside)
            with self.assertRaisesRegex(ValueError, "direct checkpoint-N child"):
                validate_training_output(args, profile)
            link = out / "checkpoint-6"
            link.symlink_to(checkpoint, target_is_directory=True)
            args.resume = str(link)
            with self.assertRaisesRegex(ValueError, "direct checkpoint-N child"):
                validate_training_output(args, profile)
            args.resume = None
            with self.assertRaisesRegex(ValueError, "fresh empty output"):
                validate_training_output(args, profile)
            self.assertEqual(meta.read_text(), old)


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


class EvaluationOutputGate(unittest.TestCase):
    def test_faults_leave_no_completion_and_allow_fresh_retry(self):
        import errno
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch
        from scripts.train_lrsum_mt5 import EVALUATION_FILES, write_evaluation_bundle

        review = {"status": "pending", "promotion_allowed": False}
        report = {"auto_promotion": False, "manual_review_file": EVALUATION_FILES[0]}
        rows = [{"id": "a"}, {"id": "b"}]
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            experiment, data = root / "experiment", root / "data"
            experiment.mkdir()
            data.mkdir()
            (experiment / "adapter").mkdir()
            (experiment / "adapter" / "weights").write_bytes(b"adapter")
            (experiment / "experiment.json").write_bytes(b"original metadata")
            (experiment / EVALUATION_FILES[0]).write_bytes(b"prior manual verdict")
            originals = {p: p.read_bytes() for p in experiment.rglob("*") if p.is_file()}
            real_open = Path.open
            for index, filename in enumerate((*EVALUATION_FILES, "EVALUATION_COMPLETE")):
                with self.subTest(filename=filename):
                    failed = root / f"failed-{index}"
                    args = SimpleNamespace(output=experiment, data=data, evaluation_output=failed)

                    def disk_full(path, *a, **kw):
                        if path == failed / filename:
                            raise OSError(errno.ENOSPC, "injected disk full")
                        return real_open(path, *a, **kw)

                    with patch.object(Path, "open", disk_full):
                        with self.assertRaises(OSError):
                            write_evaluation_bundle(args, review, report, rows)
                    self.assertFalse((failed / "EVALUATION_COMPLETE").exists())
                    with self.assertRaises(FileExistsError):
                        write_evaluation_bundle(args, review, report, rows)
                    successful = root / f"retry-{index}"
                    args.evaluation_output = successful
                    write_evaluation_bundle(args, review, report, rows)
                    self.assertTrue((successful / "EVALUATION_COMPLETE").is_file())
                    self.assertEqual(json.loads((successful / EVALUATION_FILES[0]).read_text()), review)
                    self.assertEqual(json.loads((successful / EVALUATION_FILES[1]).read_text()), report)
                    self.assertEqual([json.loads(line) for line in
                                      (successful / EVALUATION_FILES[2]).read_text().splitlines()], rows)
                    (successful / EVALUATION_FILES[0]).write_bytes(b"manual verdict")
                    snapshot = {p: p.read_bytes() for p in successful.iterdir()}
                    with self.assertRaises(FileExistsError):
                        write_evaluation_bundle(args, review, report, rows)
                    self.assertEqual(snapshot, {p: p.read_bytes() for p in successful.iterdir()})
                    self.assertEqual(originals, {p: p.read_bytes() for p in experiment.rglob("*") if p.is_file()})

    def test_legacy_names_and_partial_retry(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from scripts.train_lrsum_mt5 import EVALUATION_FILES, write_evaluation_bundle, evaluate

        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            experiment, data = root / "experiment", root / "data"
            experiment.mkdir()
            data.mkdir()
            args = SimpleNamespace(output=experiment, data=data)
            write_evaluation_bundle(args, {"status": "pending"}, {}, [{"id": 1}])
            self.assertEqual(set(p.name for p in experiment.iterdir()), set(EVALUATION_FILES))
            original = {p: p.read_bytes() for p in experiment.iterdir()}
            with self.assertRaisesRegex(FileExistsError, "--evaluation-output"):
                evaluate(args)  # Fails before any GPU import.
            args.evaluation_output = root / "retry"
            write_evaluation_bundle(args, {}, {}, [])
            self.assertEqual(original, {p: p.read_bytes() for p in experiment.iterdir()})

    def test_existing_paths_and_symlink_rejected(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from scripts.train_lrsum_mt5 import EVALUATION_FILES, evaluation_destination

        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            experiment, data, existing = root / "experiment", root / "data", root / "existing"
            for path in (experiment, data, existing):
                path.mkdir()
            alias = root / "alias"
            alias.symlink_to(existing, target_is_directory=True)
            dangling = root / "dangling"
            dangling.symlink_to(root / "absent")
            args = SimpleNamespace(output=experiment, data=data)
            for path in (experiment, data, experiment / "adapter", data / "new",
                         root, existing, alias / "new", dangling, root / "missing" / "new"):
                with self.subTest(path=path):
                    args.evaluation_output = path
                    with self.assertRaises((ValueError, FileExistsError)):
                        evaluation_destination(args)
            args.evaluation_output = None
            (experiment / EVALUATION_FILES[0]).symlink_to(root / "absent")
            with self.assertRaises(FileExistsError):
                evaluation_destination(args)

    def test_racing_destination_is_not_overwritten(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch
        from scripts.train_lrsum_mt5 import write_evaluation_bundle

        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            experiment, data, result = root / "experiment", root / "data", root / "result"
            experiment.mkdir()
            data.mkdir()
            args = SimpleNamespace(output=experiment, data=data, evaluation_output=result)
            real_mkdir = Path.mkdir

            def competing_writer(path, *a, **kw):
                if path == result:
                    real_mkdir(path)
                    (path / "manual_factuality_review.json").write_bytes(b"existing")
                return real_mkdir(path, *a, **kw)

            with patch.object(Path, "mkdir", competing_writer):
                with self.assertRaises(FileExistsError):
                    write_evaluation_bundle(args, {}, {}, [])
            self.assertEqual({p.name: p.read_bytes() for p in result.iterdir()},
                             {"manual_factuality_review.json": b"existing"})


    def test_evaluate_routes_same_adapter_to_fresh_destination(self):
        import contextlib
        import hashlib
        import json
        import sys
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from scripts import train_lrsum_mt5 as cli

        class Batch(dict):
            def to(self, device):
                return self

        tokenizer = Mock()
        tokenizer.side_effect = lambda *a, **kw: Batch(input_ids=[1, 2])
        tokenizer.decode.return_value = "summary"
        tokenizer_loader = Mock()
        tokenizer_loader.from_pretrained.return_value = tokenizer
        base_loader = Mock()
        adapter_loader = Mock()
        model = adapter_loader.from_pretrained.return_value.to.return_value.eval.return_value
        model.generate.return_value = [[1, 2]]
        fake = {
            "torch": SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True),
                                     inference_mode=contextlib.nullcontext),
            "peft": SimpleNamespace(PeftModel=adapter_loader),
            "transformers": SimpleNamespace(AutoModelForSeq2SeqLM=base_loader, AutoTokenizer=tokenizer_loader),
            "ai.inference.summarizer": SimpleNamespace(
                ExtractiveSummarizer=lambda: SimpleNamespace(
                    summarize=lambda *a, **kw: SimpleNamespace(summary="summary")),
                SummarizationParams=lambda **kw: kw),
        }
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            experiment, data = root / "experiment", root / "data"
            experiment.mkdir()
            data.mkdir()
            (experiment / "adapter").mkdir()
            (experiment / "adapter" / "weights").write_bytes(b"fixed")
            (data / "manifest.json").write_text("{}")
            metadata = json.dumps({"model_revision": cli.MODEL_REV, "dataset_revision": cli.CORPUS_REV,
                                   "data_manifest": {}, "source_tokens": 10, "target_tokens": 4})
            (experiment / "experiment.json").write_text(metadata)
            legacy = {experiment / name: f"legacy-{name}".encode() for name in cli.EVALUATION_FILES}
            for path, content in legacy.items():
                path.write_bytes(content)
            original_manifest = (data / "manifest.json").read_bytes()
            args = SimpleNamespace(output=experiment, data=data, test_per_language=1,
                                   evaluation_output=root / "first")
            rows = [{**row(lang), "language": lang} for lang in cli.LANGUAGES.values()]
            real_open = Path.open

            def fail(path, *a, **kw):
                if path == args.evaluation_output / cli.EVALUATION_FILES[1]:
                    raise OSError("injected write error")
                return real_open(path, *a, **kw)

            with patch.dict(sys.modules, fake), patch.object(cli, "read_prepared", return_value=rows):
                with patch.object(Path, "open", fail):
                    with self.assertRaises(OSError):
                        cli.evaluate(args)
                self.assertFalse((args.evaluation_output / "EVALUATION_COMPLETE").exists())
                args.evaluation_output = root / "retry"
                with contextlib.redirect_stdout(__import__("io").StringIO()):
                    cli.evaluate(args)
            self.assertTrue((args.evaluation_output / "EVALUATION_COMPLETE").exists())
            self.assertEqual((experiment / "adapter" / "weights").read_bytes(), b"fixed")
            self.assertEqual(legacy, {path: path.read_bytes() for path in legacy})
            self.assertEqual((data / "manifest.json").read_bytes(), original_manifest)
            for name in cli.EVALUATION_FILES:
                file = args.evaluation_output / name
                self.assertTrue(file.is_file() and not file.is_symlink())
            self.assertEqual((experiment / "experiment.json").read_text(), metadata)
            self.assertEqual(tokenizer_loader.from_pretrained.call_count, 2)
            for call in tokenizer_loader.from_pretrained.call_args_list:
                self.assertEqual(call.args[0], experiment / "adapter")
            for call in adapter_loader.from_pretrained.call_args_list:
                self.assertEqual(call.args[1], experiment / "adapter")
            result = json.loads((args.evaluation_output / cli.EVALUATION_FILES[1]).read_text())
            self.assertEqual(result["evaluation_input"]["experiment_sha256"],
                             hashlib.sha256(metadata.encode()).hexdigest())
            self.assertFalse(result["auto_promotion"])
            self.assertEqual(result["manual_fixture_count"], 6)
            self.assertEqual(len((args.evaluation_output / cli.EVALUATION_FILES[2]).read_text().splitlines()), 3)


    def test_flush_failure_does_not_mark_complete(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch
        from scripts.train_lrsum_mt5 import EVALUATION_FILES, write_evaluation_bundle
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            experiment, data, result = root / "experiment", root / "data", root / "result"
            experiment.mkdir()
            data.mkdir()
            args = SimpleNamespace(output=experiment, data=data, evaluation_output=result)
            with patch("scripts.train_lrsum_mt5.os.fsync", side_effect=OSError("injected flush error")):
                with self.assertRaises(OSError):
                    write_evaluation_bundle(args, {}, {}, [])
            self.assertTrue((result / EVALUATION_FILES[0]).exists())
            self.assertFalse((result / "EVALUATION_COMPLETE").exists())

if __name__ == "__main__":
    unittest.main()
