"""Phase 4 — LoRA/PEFT fine-tuning, checkpoint resume, and Model Registry tests."""

from pathlib import Path

import torch
from transformers import T5Config, T5ForConditionalGeneration

from ai.evaluation.metrics import EvaluationReport
from ai.models.registry import ModelRegistry, ModelVersion, evaluate_promotion
from ai.training.lora_trainer import LoRATrainingConfig, find_latest_checkpoint, train_lora_steps

ROOT = Path(__file__).resolve().parent.parent


def _make_tiny_seq2seq() -> T5ForConditionalGeneration:
    cfg = T5Config(
        vocab_size=128,
        d_model=32,
        d_kv=16,
        d_ff=64,
        num_layers=1,
        num_heads=2,
        decoder_start_token_id=0,
    )
    return T5ForConditionalGeneration(cfg)


def test_lora_config_yaml_loads():
    cfg = LoRATrainingConfig.from_yaml(ROOT / "configs" / "training" / "lora_seq2seq.yaml")
    assert cfg.lora_r == 8
    assert cfg.lora_alpha == 16
    assert "q" in cfg.target_modules


def test_lora_training_and_checkpoint_resume(tmp_path: Path):
    cfg = LoRATrainingConfig(base_model="tiny-t5", lora_r=4, lora_alpha=8, target_modules=("q", "v"))
    batches = [
        {
            "input_ids": torch.randint(1, 100, (2, 12)),
            "labels": torch.randint(1, 100, (2, 6)),
        }
        for _ in range(2)
    ]

    # Run 1: initial 2 steps
    res1 = train_lora_steps(_make_tiny_seq2seq(), batches, cfg, tmp_path / "run", resume=True)
    assert res1["resumed_from_step"] == 0
    assert res1["final_step"] == 2
    assert res1["final_loss"] > 0

    latest = find_latest_checkpoint(tmp_path / "run")
    assert latest is not None
    assert latest[1]["step"] == 2

    # Run 2: resume from step 2 -> finishes at step 4
    res2 = train_lora_steps(_make_tiny_seq2seq(), batches, cfg, tmp_path / "run", resume=True)
    assert res2["resumed_from_step"] == 2
    assert res2["final_step"] == 4


def test_model_registry_promotion_gate(tmp_path: Path):
    baseline = EvaluationReport(
        model_name="google/mt5-small",
        num_samples=20,
        rouge1=0.35,
        rouge2=0.15,
        rougeL=0.30,
        semantic_similarity=0.60,
        number_preservation=0.95,
        compression_ratio=0.30,
        repetition_rate=0.02,
        avg_latency_seconds=1.2,
        peak_rss_mb=900.0,
    )
    better = EvaluationReport(
        model_name="google/mt5-small-lora-v1",
        num_samples=20,
        rouge1=0.40,
        rouge2=0.19,
        rougeL=0.34,
        semantic_similarity=0.66,
        number_preservation=0.96,
        compression_ratio=0.28,
        repetition_rate=0.03,
        avg_latency_seconds=1.25,
        peak_rss_mb=920.0,
    )
    regressed = EvaluationReport(
        model_name="google/mt5-small-lora-bad",
        num_samples=20,
        rouge1=0.39,
        rouge2=0.18,
        rougeL=0.33,
        semantic_similarity=0.62,
        number_preservation=0.80,  # factual drop!
        compression_ratio=0.28,
        repetition_rate=0.25,  # high repetition!
        avg_latency_seconds=1.25,
        peak_rss_mb=920.0,
    )

    assert evaluate_promotion(baseline, better).approved is True
    assert evaluate_promotion(baseline, regressed).approved is False

    registry = ModelRegistry(tmp_path / "registry.json")
    registry.register(
        ModelVersion(
            model_id="multilingual-summarizer",
            version="v1.0.0",
            base_model="google/mt5-small",
            adapter_path="checkpoints/v1",
            license="Apache-2.0",
            status="promoted",
            metrics=better.to_dict(),
        )
    )
    promoted = registry.get_latest_promoted("multilingual-summarizer")
    assert promoted is not None
    assert promoted.version == "v1.0.0"
