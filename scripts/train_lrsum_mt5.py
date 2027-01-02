"""Pinned LR-Sum data preparation and mT5-base LoRA experiment, never auto-publishes."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from ai.rouge import ROUGE_PROTOCOL, ROUGE_UNICODE_VERSION, compute_rouge

CORPUS = "bltlab/lr-sum"
CORPUS_REV = "deb2e73ce53e42ceda31297a991afa138ee665a8"
MODEL = "google/mt5-base"
MODEL_REV = "2eb15465c5dd7f72a8f7984306ad05ebc3dd1e1f"
LANGUAGES = {"eng": "en", "rus": "ru", "uzb": "uz"}
SPLITS = ("test", "validation", "train")  # Prefer held-out rows if duplicates occur.
EXPECTED = {"eng": (2622, 2621, 20976), "rus": (1351, 1351, 10812), "uzb": (1196, 1195, 9568)}
# SHA-256 and lengths from the immutable nine-shard audit in EVAL-LRSUM-20261228.md.
# These describe the original CC BY 4.0 LR-Sum Parquet bytes at CORPUS_REV.
PINNED_SHARDS = {
    ("eng", "train"): (48079283, "2df16925911f6c0df1e39091509fcc1881cf7f810165a65ba83921ee30f447f2"),
    ("eng", "validation"): (5988387, "a1952d57879f7e22d0fd986cbf52aedb7d68ff3fb542b8012a5702864a3e3e0c"),
    ("eng", "test"): (6073493, "28ecfe90eea70859e7e2de387580f5a39722a2ec2f1952252c1ce2a4b52dd18e"),
    ("rus", "train"): (39111854, "bbb96b4fff02d25477a15ef264b34610270d76e831149398c633831e3e8d0e23"),
    ("rus", "validation"): (4893694, "fb9d400bf7cdca9a46f7d7567b1a013289ef1df56ab32df0966adf8f6e12b624"),
    ("rus", "test"): (4943975, "651caf386df3794a95f937a4098accd98172f094cec7e0440f41d4af780c2f84"),
    ("uzb", "train"): (18377926, "493e7459517343d56a4eec517060a19d4c7031bae976592649c76438da089001"),
    ("uzb", "validation"): (2280233, "d9e1d9b21a80771335a0b8078f75208edc1f93786d29339053f956ccc6dff9d8"),
    ("uzb", "test"): (2351255, "7c136a435760344a012d36112fc8ffd97f32b80fe1cb97346bc4ce273966317a"),
}
PREFIX = {"en": "Summarize: ", "ru": "Кратко изложи: ", "uz": "Qisqacha mazmuni: "}
SEED = 42


def clean(value):
    return " ".join(unicodedata.normalize("NFC", str(value or "")).split())


def fingerprint(value):
    return hashlib.sha256(clean(value).casefold().encode()).hexdigest()


def keys(row):
    url = urlsplit(row["url"])
    return {
        ("source", fingerprint(row["text"])),
        ("title", fingerprint(row["title"])),
        ("id", row["id"]),
        ("url", (url.netloc.lower() + url.path).rstrip("/")),
    }


def prepare_rows(raw):
    """Retain official splits; deduplicate across all languages by article identity/title/text."""
    output = {split: [] for split in SPLITS}
    drops = Counter()
    seen = set()
    for split in SPLITS:
        for config, lang in LANGUAGES.items():
            for source in raw[(config, split)]:
                row = {k: clean(source.get(k)) for k in ("id", "url", "title", "text", "summary")}
                url = urlsplit(row["url"])
                if not all(row.values()) or url.scheme not in ("https", "http") or not url.netloc:
                    drops[(config, split, "missing")] += 1
                    continue
                identities = keys(row)
                if seen.intersection(identities):
                    drops[(config, split, "duplicate")] += 1
                    continue
                seen.update(identities)
                if len(row["text"].split()) < 20 or not 5 <= len(row["summary"].split()) < len(row["text"].split()):
                    drops[(config, split, "length")] += 1
                    continue
                row.update(language=lang, config=config, split=split, license="CC BY 4.0",
                           dataset=CORPUS, revision=CORPUS_REV)
                output[split].append(row)
    return output, {"/".join(k): n for k, n in sorted(drops.items())}


def write_prepared(directory, raw, *, source_shards=None):
    output, drops = prepare_rows(raw)
    directory.mkdir(parents=True, exist_ok=True)
    manifest = {"dataset": CORPUS, "revision": CORPUS_REV, "license": "CC BY 4.0",
                "model": MODEL, "model_revision": MODEL_REV, "excluded": drops, "splits": {}}
    if source_shards is not None:
        manifest["source_shards"] = source_shards
    for split, rows in output.items():
        target = directory / f"{split}.jsonl"
        data = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        target.write_text(data, encoding="utf-8")
        counts = dict(Counter(row["language"] for row in rows))
        if set(counts) != set(LANGUAGES.values()):
            raise ValueError(f"{split} missing a language: {counts}")
        manifest["splits"][split] = {"counts": counts, "sha256": hashlib.sha256(data.encode()).hexdigest()}
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def decode_pinned_shard(response, pair, read_table):
    """Authenticate exact bounded bytes before letting the Parquet decoder see them."""
    import io

    config, split = pair
    expected_size, expected_hash = PINNED_SHARDS[pair]
    label = f"{config}/{split}"
    data = bytearray()
    digest = hashlib.sha256()
    # Read at most the audited length plus one byte to detect oversized responses.
    while len(data) <= expected_size:
        chunk = response.read(min(1024 * 1024, expected_size + 1 - len(data)))
        if not chunk:
            break
        data.extend(chunk)
        digest.update(chunk)
    if len(data) != expected_size:
        raise ValueError(f"Unexpected pinned shard byte length {label}: {len(data)} != {expected_size}")
    if digest.hexdigest() != expected_hash:
        raise ValueError(f"Unexpected pinned shard SHA-256 {label}")
    table = read_table(io.BytesIO(data))
    expected_rows = EXPECTED[config][SPLITS.index(split)]
    if table.num_rows != expected_rows:
        raise ValueError(f"Unexpected pinned split size {label}")
    return table.to_pylist()


def audited_source_shards():
    return {
        f"{config}/{split}": {"bytes": size, "sha256": digest,
                              "rows": EXPECTED[config][SPLITS.index(split)]}
        for (config, split), (size, digest) in PINNED_SHARDS.items()
    }


def load_pinned_parquet():
    """Read exact revision shards directly, without mutable viewer/cache state."""
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    import pyarrow.parquet as pq

    def fetch(pair):
        config, split = pair
        url = f"https://huggingface.co/datasets/{CORPUS}/resolve/{CORPUS_REV}/{config}/{split}-00000-of-00001.parquet"
        with urllib.request.urlopen(url, timeout=120) as response:
            return pair, decode_pinned_shard(response, pair, pq.read_table)

    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(fetch, [(config, split) for config in LANGUAGES for split in SPLITS]))


def fetch_data(directory):
    raw = load_pinned_parquet()
    print(json.dumps(write_prepared(directory, raw, source_shards=audited_source_shards()), indent=2))


def read_prepared(directory, split):
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["revision"] != CORPUS_REV:
        raise ValueError("Unexpected corpus revision")
    contents = (directory / f"{split}.jsonl").read_bytes()
    if hashlib.sha256(contents).hexdigest() != manifest["splits"][split]["sha256"]:
        raise ValueError(f"Modified {split} split")
    return [json.loads(line) for line in contents.decode().splitlines()]


def balanced_sample(rows, cap, seed=SEED):
    rng = random.Random(seed)
    groups = {lang: [] for lang in LANGUAGES.values()}
    for row in rows:
        groups[row["language"]].append(row)
    n = min(cap, *(len(group) for group in groups.values()))
    if n <= 0:
        raise ValueError("All three languages required")
    out = [row for group in groups.values() for row in rng.sample(group, n)]
    rng.shuffle(out)
    return out


def input_text(row):
    return PREFIX[row["language"]] + row["title"] + "\n" + row["text"]


def numbers(text):
    text = unicodedata.normalize("NFKC", text).replace("−", "-")
    text = re.sub(r"(?<=\d) (?=\d{3}(?:\D|$))", "", text)
    pats = re.findall(r"(?:(?<![\w])[-+])?\d+(?:[.,]\d+)?(?:\s*(?:%|percent\b|foiz\b|процент(?:а|ов)?\b))?", text, re.I)
    return {re.sub(r"\s*(?:%|percent|foiz|процент(?:а|ов)?)$", "%", s, flags=re.I).replace(",", ".").lstrip("+") for s in pats}


def fact_metrics(row, prediction):
    source = numbers(row["title"] + " " + row["text"])
    reference = source & numbers(row["summary"])
    predicted = numbers(prediction)
    return {"unsupported_numbers": len(predicted - source), "reference_numbers": len(reference),
            "retained_reference_numbers": len(reference & predicted), "empty": int(not prediction.strip())}


def checkpoint_options(interval):
    """Use matched validation/save steps for recoverable GPU pilots; preserve epoch default."""
    if interval < 0:
        raise ValueError("Checkpoint interval cannot be negative")
    if interval:
        return {"eval_strategy": "steps", "save_strategy": "steps",
                "eval_steps": interval, "save_steps": interval}
    return {"eval_strategy": "epoch", "save_strategy": "epoch"}


def verify_sentencepiece_protobuf():
    """Exercise the actual generated schema without loading tokenizer/model/data files."""
    try:
        from sentencepiece import sentencepiece_model_pb2

        original = sentencepiece_model_pb2.ModelProto()
        original.trainer_spec.vocab_size = 17
        restored = sentencepiece_model_pb2.ModelProto()
        restored.ParseFromString(original.SerializeToString())
        if restored.trainer_spec.vocab_size != 17:
            raise ValueError("SentencePiece schema round-trip changed the test value")
    except Exception as exc:
        raise RuntimeError(
            "SentencePiece/Protobuf preflight failed. In a fresh authorized training environment "
            "use sentencepiece==0.2.0 and protobuf==6.33.6 as documented in "
            "docs/lrsum_mt5_experiment.md; check the original error. "
            "No model or training data was loaded."
        ) from exc


def training_precision_profile(torch):
    """One directly launched NVIDIA CUDA GPU; never infer BF16 from emulation."""
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for this experiment; no CPU training fallback")
    version = str(torch.__version__)
    if not re.fullmatch(r"2\.[678]\.\d+(?:\+[\w.]+)?", version):
        raise RuntimeError(f"Unsupported PyTorch {version}; require stable >=2.6,<2.9")
    runtime = torch.version.cuda
    if not runtime or torch.version.hip:
        raise RuntimeError("One NVIDIA CUDA device required; ROCm is not validated")
    if torch.cuda.device_count() != 1 or torch.cuda.current_device() != 0:
        raise RuntimeError("Expose exactly one NVIDIA CUDA GPU (logical cuda:0) for this CLI")
    if torch.distributed.is_initialized():
        raise RuntimeError("Distributed training is not supported by this CLI precision profile")
    for name in ("WORLD_SIZE", "LOCAL_WORLD_SIZE", "PMI_SIZE", "OMPI_COMM_WORLD_SIZE", "MV2_COMM_WORLD_SIZE"):
        if os.environ.get(name, "1") != "1":
            raise RuntimeError(f"Distributed environment {name} is unsupported")
    if os.environ.get("LOCAL_RANK", "-1") != "-1" or os.environ.get("RANK", "0") != "0":
        raise RuntimeError("Direct single-process CUDA launch required")
    for name in ("ACCELERATE_USE_CPU", "ACCELERATE_USE_DEEPSPEED", "ACCELERATE_USE_FSDP",
                 "ACCELERATE_USE_MEGATRON_LM", "ACCELERATE_USE_SAGEMAKER"):
        if os.environ.get(name, "false").lower() not in ("", "0", "false", "no", "off"):
            raise RuntimeError(f"Unsupported training backend override: {name}")
    if os.environ.get("ACCELERATE_TORCH_DEVICE", "cuda:0") != "cuda:0":
        raise RuntimeError("Conflicting ACCELERATE_TORCH_DEVICE; use logical cuda:0")
    properties = torch.cuda.get_device_properties(0)
    native = bool(torch.cuda.is_bf16_supported(including_emulation=False))
    if native and properties.major < 8:
        raise RuntimeError("Inconsistent native BF16 capability; stop rather than enable emulation")
    mixed = "bf16" if native else "no"
    inherited = os.environ.get("ACCELERATE_MIXED_PRECISION")
    if inherited is not None and inherited != mixed:
        raise RuntimeError(f"Conflicting ACCELERATE_MIXED_PRECISION: expected {mixed}; clear the override")
    return {"policy": "single-nvidia-native-bf16-v1", "device_index": 0, "device_count": 1,
            "device_name": properties.name, "compute_capability": [properties.major, properties.minor],
            "total_memory_bytes": properties.total_memory, "cuda_runtime": runtime, "torch_version": version,
            "mixed_precision": mixed, "bf16": native, "fp16": False}


def validate_training_output(args, profile):
    """Reject unknown outputs and cross-run/legacy resumes before any model access."""
    output = args.output
    metadata = output / "experiment.json"
    if output.is_symlink() or (output.exists() and not output.is_dir()) or metadata.is_symlink():
        raise ValueError("Invalid output or symlink; choose a fresh output directory")
    if args.resume:
        checkpoint = Path(args.resume)
        if (checkpoint.is_symlink() or not checkpoint.is_dir()
                or not re.fullmatch(r"checkpoint-[1-9]\d*", checkpoint.name)
                or checkpoint.resolve().parent != output.resolve()):
            raise ValueError("Resume must be a direct checkpoint-N child of the selected output directory")
        if not metadata.is_file():
            raise ValueError("Resume metadata missing; preserve existing files and choose a fresh output directory")
        try:
            existing = json.loads(metadata.read_text())
        except (OSError, ValueError) as exc:
            raise ValueError("Unreadable resume metadata; preserve existing files and choose a fresh output directory") from exc
        if not isinstance(existing, dict) or existing.get("precision_profile") != profile:
            raise ValueError("Legacy or mismatched precision profile; preserve existing files and choose a fresh output directory")
        return metadata, existing, str(checkpoint.resolve())
    if output.exists() and any(output.iterdir()):
        raise ValueError("Existing or unknown output; choose a fresh empty output directory")
    return metadata, None, None


def verify_configured_precision(config, profile):
    expected = profile["mixed_precision"]
    if (str(config.device) != "cuda:0" or config.n_gpu != 1 or config.world_size != 1
            or config.parallel_mode.value != "not_parallel"
            or config.bf16 != profile["bf16"] or config.fp16
            or os.environ.get("ACCELERATE_MIXED_PRECISION", "no") != expected):
        raise RuntimeError("TrainingArguments device/precision does not match the selected CUDA profile")


def verify_effective_precision(trainer, torch, profile):
    accelerator = trainer.accelerator
    device = accelerator.device
    if (device.type != "cuda" or device.index not in (None, 0) or torch.cuda.current_device() != 0
            or accelerator.num_processes != 1 or accelerator.distributed_type.value != "NO"
            or accelerator.mixed_precision != profile["mixed_precision"]):
        raise RuntimeError("Accelerator effective device/precision differs from the selected CUDA profile")


def train(args):
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for this experiment; no CPU training fallback")
    verify_sentencepiece_protobuf()
    profile = training_precision_profile(torch)
    metadata, existing, resume = validate_training_output(args, profile)
    training = balanced_sample(read_prepared(args.data, "train"), args.train_per_language)
    validation = balanced_sample(read_prepared(args.data, "validation"), args.validation_per_language)
    experiment = {"model": MODEL, "model_revision": MODEL_REV, "dataset_revision": CORPUS_REV,
        "train_count": len(training), "validation_count": len(validation),
        "source_tokens": args.source_tokens, "target_tokens": args.target_tokens, "epochs": args.epochs,
        "checkpoint_steps": args.checkpoint_steps, "seed": SEED, "precision_profile": profile,
        "data_manifest": json.loads((args.data / "manifest.json").read_text())}
    if existing is not None and existing != experiment:
        raise ValueError("Resume configuration or corpus manifest changed; choose a fresh output directory")

    from datasets import Dataset
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import (AutoModelForSeq2SeqLM, AutoTokenizer, DataCollatorForSeq2Seq,
                              Seq2SeqTrainer, Seq2SeqTrainingArguments, set_seed)
    config = Seq2SeqTrainingArguments(output_dir=str(args.output), seed=SEED, data_seed=SEED,
        num_train_epochs=args.epochs, learning_rate=2e-4, per_device_train_batch_size=1,
        per_device_eval_batch_size=1, gradient_accumulation_steps=16, gradient_checkpointing=True,
        bf16=profile["bf16"], fp16=False, **checkpoint_options(args.checkpoint_steps),
        save_total_limit=2, load_best_model_at_end=True, metric_for_best_model="eval_loss",
        greater_is_better=False, report_to="none", logging_steps=25, predict_with_generate=False,
        push_to_hub=False)
    verify_configured_precision(config, profile)
    print(f"CUDA precision profile: {json.dumps(profile, ensure_ascii=False)}")
    if not profile["bf16"]:
        print("Native BF16 unavailable: FP32 only; memory fit and speed are not established.")
    set_seed(SEED)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REV)
    base = AutoModelForSeq2SeqLM.from_pretrained(MODEL, revision=MODEL_REV, use_safetensors=False, weights_only=True)
    model = get_peft_model(base, LoraConfig(task_type=TaskType.SEQ_2_SEQ_LM, r=16,
                           lora_alpha=32, lora_dropout=.05, target_modules=["q", "v"]))
    model.config.use_cache = False
    if hasattr(model, "enable_input_require_grads"):
        model.enable_input_require_grads()
    model.print_trainable_parameters()

    def tokenize(batch):
        return tokenizer([input_text(row) for row in batch], truncation=True, max_length=args.source_tokens)

    def make(rows):
        inputs = tokenize(rows)
        inputs["labels"] = tokenizer(text_target=[row["summary"] for row in rows],
                                     truncation=True, max_length=args.target_tokens)["input_ids"]
        return Dataset.from_dict(inputs)

    trainer = Seq2SeqTrainer(model=model, args=config, train_dataset=make(training),
        eval_dataset=make(validation), processing_class=tokenizer,
        data_collator=DataCollatorForSeq2Seq(tokenizer, model=model))
    verify_effective_precision(trainer, torch, profile)
    args.output.mkdir(parents=True, exist_ok=True)
    if existing is None:
        with metadata.open("x", encoding="utf-8") as target:
            json.dump(experiment, target, indent=2)
    trainer.train(resume_from_checkpoint=resume)
    trainer.save_model(str(args.output / "adapter"))
    tokenizer.save_pretrained(args.output / "adapter")


def aggregate_metrics(group):
    """Aggregate one comparable stratum; no false zero mean when it is empty."""
    summary = {"count": len(group)}
    for name in ("candidate", "extractive"):
        metrics = [r[name + "_metrics"] for r in group]
        summary[name] = {
            **{key: (sum(m[key] for m in metrics) / len(metrics)) if metrics else None
               for key in ("rouge1", "rouge2", "rougeL")},
            "unsupported_number_outputs": sum(m["unsupported_numbers"] > 0 for m in metrics),
            "reference_numbers": sum(m["reference_numbers"] for m in metrics),
            "retained_reference_numbers": sum(m["retained_reference_numbers"] for m in metrics),
            "empty_outputs": sum(m["empty"] for m in metrics),
        }
    return summary


def stratified_report(results):
    for row in results:
        for arm in ("candidate", "extractive"):
            metrics = row[arm + "_metrics"]
            if (metrics.get("rouge_protocol") != ROUGE_PROTOCOL
                    or metrics.get("rouge_unicode_version") != ROUGE_UNICODE_VERSION):
                raise ValueError("Missing or mixed ROUGE protocol; recompute both arms from predictions")
    report = {"rouge_protocol": ROUGE_PROTOCOL, "rouge_unicode_version": ROUGE_UNICODE_VERSION,
              "human_review_required": True, "auto_promotion": False,
              "promotion_status": "blocked_pending_manual_review",
              "metric_warning": "Number-set matches and ROUGE do not establish role or factual correctness.",
              "comparison_warning": "Candidate sees token-limited context; extractive baseline sees full document.",
              "languages": {}}
    for lang in LANGUAGES.values():
        group = [row for row in results if row["language"] == lang]
        truncated = [row for row in group if row["truncated"]]
        untruncated = [row for row in group if not row["truncated"]]
        item = aggregate_metrics(group)
        item["source_truncated"] = len(truncated)
        item["strata"] = {"truncated": aggregate_metrics(truncated),
                          "untruncated": aggregate_metrics(untruncated)}
        report["languages"][lang] = item
    return report


EVALUATION_FILES = ("manual_factuality_review.json", "heldout_report.json", "heldout_predictions.jsonl")


def evaluation_destination(args):
    """Preflight an independent fresh result directory, or preserve legacy paths."""
    requested = getattr(args, "evaluation_output", None)
    if requested is None:
        for name in EVALUATION_FILES:
            path = args.output / name
            if path.exists() or path.is_symlink():
                raise FileExistsError(
                    f"Preserve existing evaluation artifacts: {path}. "
                    "Retry with the same --output and a fresh --evaluation-output."
                )
        return args.output, False

    destination = requested.absolute()
    if destination.resolve() != destination:
        raise ValueError("Evaluation output must not use symlinks or parent traversal")
    for root in (args.output.resolve(), args.data.resolve()):
        if destination == root or root in destination.parents or destination in root.parents:
            raise ValueError("Evaluation output must be separate from experiment and prepared data")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Evaluation output already exists; choose a fresh --evaluation-output")
    if not destination.parent.is_dir():
        raise ValueError("Evaluation output must have an existing parent directory")
    return destination, True


def write_evaluation_bundle(args, review, report, results):
    """Never replace an artifact. A separate result has a last-written completion marker."""
    destination, separate = evaluation_destination(args)
    if separate:
        # Exclusive reservation: an existing directory, file or symlink wins.
        destination.mkdir(mode=0o700)
    # Exclusive file creation rejects even dangling symlinks. The parent must
    # be a trusted private workspace, not a concurrently modified directory.
    payloads = (
        json.dumps(review, ensure_ascii=False, indent=2),
        json.dumps(report, indent=2),
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in results),
    )
    for name, payload in zip(EVALUATION_FILES, payloads):
        with (destination / name).open("x", encoding="utf-8") as target:
            target.write(payload)
            target.flush()
            os.fsync(target.fileno())
    if separate:
        # Only complete writes reach here. An interrupted directory is retained
        # for inspection, and a retry uses a different fresh destination.
        # This is a process-level marker, not a power-loss durability promise.
        with (destination / "EVALUATION_COMPLETE").open("x", encoding="utf-8"):
            pass


def evaluate(args):
    evaluation_destination(args)
    import torch
    from peft import PeftModel
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    from scripts.lrsum_factuality import probes, review_template
    from ai.inference.summarizer import ExtractiveSummarizer, SummarizationParams
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for generating checkpoint benchmark")
    experiment_bytes = (args.output / "experiment.json").read_bytes()
    experiment = json.loads(experiment_bytes)
    if (experiment["model_revision"] != MODEL_REV or experiment["dataset_revision"] != CORPUS_REV
            or experiment["data_manifest"] != json.loads((args.data / "manifest.json").read_text())):
        raise ValueError("Checkpoint provenance mismatch")
    tokenizer = AutoTokenizer.from_pretrained(args.output / "adapter")
    base = AutoModelForSeq2SeqLM.from_pretrained(MODEL, revision=MODEL_REV, use_safetensors=False, weights_only=True)
    model = PeftModel.from_pretrained(base, args.output / "adapter").to("cuda").eval()
    baseline = ExtractiveSummarizer()
    rows = balanced_sample(read_prepared(args.data, "test"), args.test_per_language)
    results = []
    manual_cases = []

    def generate(row):
        full = tokenizer(input_text(row), truncation=False)
        input_tokens = len(full["input_ids"])
        truncated = input_tokens > experiment["source_tokens"]
        batch = tokenizer(input_text(row), return_tensors="pt", truncation=True,
                          max_length=experiment["source_tokens"]).to("cuda")
        visible_context = tokenizer.decode(batch["input_ids"][0], skip_special_tokens=True)
        ids = model.generate(**batch, max_new_tokens=experiment["target_tokens"],
                             num_beams=4, do_sample=False)
        predicted = tokenizer.decode(ids[0], skip_special_tokens=True)
        extractive = baseline.summarize(row["title"] + " " + row["text"],
            SummarizationParams(max_length=90, min_length=15)).summary
        return predicted, extractive, truncated, input_tokens, visible_context

    with torch.inference_mode():
        for row in rows:
            predicted, extractive, truncated, input_tokens, visible_context = generate(row)
            entry = {"id": row["id"], "url": row["url"], "language": row["language"],
                     "truncated": truncated, "input_tokens": input_tokens, "reference": row["summary"],
                     "rouge_protocol": ROUGE_PROTOCOL, "rouge_unicode_version": ROUGE_UNICODE_VERSION,
                     "full_source": row["title"] + "\n" + row["text"], "candidate_visible_context": visible_context,
                     "candidate": predicted, "extractive": extractive}
            for name, prediction in (("candidate", predicted), ("extractive", extractive)):
                entry[name + "_metrics"] = {**fact_metrics(row, prediction), **compute_rouge(prediction, row["summary"]),
                                            "rouge_protocol": ROUGE_PROTOCOL,
                                            "rouge_unicode_version": ROUGE_UNICODE_VERSION}
            results.append(entry)
        for row in probes():
            predicted, extractive, truncated, _, visible_context = generate(row)
            manual_cases.append(review_template(row, predicted, extractive,
                source_truncated=truncated, visible_context=visible_context))

    report = stratified_report(results)
    report["manual_fixture_count"] = len(manual_cases)
    report["manual_review_file"] = "manual_factuality_review.json"
    if getattr(args, "evaluation_output", None) is not None:
        report["evaluation_input"] = {"experiment_sha256": hashlib.sha256(experiment_bytes).hexdigest(),
                                      "test_per_language": args.test_per_language}
    review = {"status": "pending", "promotion_allowed": False,
              "heldout_sample_review": "pending", "reviewer": None,
              "instructions": "Review all frozen probes and stratified held-out samples. Check roles, negation, names, quantities, units, critical omissions, and source visibility. Reject unsupported or critical errors; inaccessible facts require source-grounded fallback. Numeric metrics alone cannot clear review.",
              "cases": manual_cases}
    write_evaluation_bundle(args, review, report, results)
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "train", "evaluate"])
    parser.add_argument("--data", type=Path, default=Path("data/lr-sum"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/mt5-base-lrsum"))
    parser.add_argument("--evaluation-output", type=Path,
                        help="Fresh separate evaluation result directory (evaluate only)")
    parser.add_argument("--source-tokens", type=int, default=768)
    parser.add_argument("--target-tokens", type=int, default=128)
    parser.add_argument("--train-per-language", type=int, default=9000)
    parser.add_argument("--validation-per-language", type=int, default=300)
    parser.add_argument("--test-per-language", type=int, default=300)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--checkpoint-steps", type=int, default=0,
                        help="Save and validate every N optimizer steps; default saves per epoch")
    parser.add_argument("--resume", default=None, help="Explicit Trainer checkpoint directory")
    args = parser.parse_args()
    if args.evaluation_output is not None and args.stage != "evaluate":
        parser.error("--evaluation-output is only valid for evaluate")
    if args.stage == "prepare":
        fetch_data(args.data)
    elif args.stage == "train":
        train(args)
    else:
        evaluate(args)


if __name__ == "__main__":
    main()
