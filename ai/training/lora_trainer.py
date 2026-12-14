"""LoRA/PEFT fine-tuning pipeline with checkpoint save and resume support."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import torch
import yaml
from peft import LoraConfig, PeftModel, TaskType, get_peft_model

from ai.inference.summarizer import detect_device


@dataclass(slots=True)
class LoRATrainingConfig:
    base_model: str
    lora_r: int = 8
    lora_alpha: int = 16
    lora_dropout: float = 0.05
    target_modules: tuple[str, ...] = ("q", "v")
    learning_rate: float = 3e-4
    batch_size: int = 2
    gradient_accumulation_steps: int = 4
    num_epochs: int = 1
    max_source_length: int = 512
    max_target_length: int = 128

    @classmethod
    def from_yaml(cls, path: Path) -> LoRATrainingConfig:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        lora = raw.get("lora", {})
        train = raw.get("training", {})
        return cls(
            base_model=raw["base_model"],
            lora_r=int(lora.get("r", 8)),
            lora_alpha=int(lora.get("lora_alpha", 16)),
            lora_dropout=float(lora.get("lora_dropout", 0.05)),
            target_modules=tuple(lora.get("target_modules", ["q", "v"])),
            learning_rate=float(train.get("learning_rate", 3e-4)),
            batch_size=int(train.get("batch_size", 2)),
            gradient_accumulation_steps=int(train.get("gradient_accumulation_steps", 4)),
            num_epochs=int(train.get("num_epochs", 1)),
            max_source_length=int(train.get("max_source_length", 512)),
            max_target_length=int(train.get("max_target_length", 128)),
        )


def build_lora_config(cfg: LoRATrainingConfig) -> LoraConfig:
    """Create a PEFT LoraConfig for Seq2Seq summarization models."""
    return LoraConfig(
        task_type=TaskType.SEQ_2_SEQ_LM,
        r=cfg.lora_r,
        lora_alpha=cfg.lora_alpha,
        lora_dropout=cfg.lora_dropout,
        target_modules=list(cfg.target_modules),
    )


def save_training_checkpoint(
    peft_model: PeftModel,
    output_dir: Path,
    step: int,
    loss: float,
) -> Path:
    """Save LoRA adapter weights and resumable training state."""
    ckpt_dir = output_dir / f"checkpoint-{step}"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    peft_model.save_pretrained(ckpt_dir)
    state = {"step": step, "loss": round(float(loss), 6)}
    (ckpt_dir / "trainer_state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return ckpt_dir


def find_latest_checkpoint(output_dir: Path) -> tuple[Path, dict[str, Any]] | None:
    """Locate the highest-step checkpoint in output_dir for resuming training."""
    if not output_dir.exists():
        return None
    ckpts: list[tuple[int, Path, dict[str, Any]]] = []
    for child in output_dir.iterdir():
        state_file = child / "trainer_state.json"
        if child.is_dir() and child.name.startswith("checkpoint-") and state_file.is_file():
            state = json.loads(state_file.read_text(encoding="utf-8"))
            ckpts.append((int(state.get("step", 0)), child, state))
    if not ckpts:
        return None
    ckpts.sort(key=lambda item: item[0])
    _, best_dir, best_state = ckpts[-1]
    return best_dir, best_state


def train_lora_steps(
    base_model: Any,
    batches: list[dict[str, torch.Tensor]],
    cfg: LoRATrainingConfig,
    output_dir: Path,
    resume: bool = True,
) -> dict[str, Any]:
    """Run LoRA fine-tuning steps with automatic checkpoint resumption."""
    device = detect_device("auto")
    latest = find_latest_checkpoint(output_dir) if resume else None

    if latest is not None:
        ckpt_dir, state = latest
        start_step = int(state["step"])
        model = PeftModel.from_pretrained(base_model, ckpt_dir, is_trainable=True)
    else:
        start_step = 0
        model = get_peft_model(base_model, build_lora_config(cfg))

    model.to(device)
    model.train()
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=cfg.learning_rate,
    )

    step = start_step
    last_loss = 0.0
    for batch in batches:
        moved = {k: v.to(device) for k, v in batch.items()}
        outputs = model(**moved)
        loss = outputs.loss
        loss.backward()
        optimizer.step()
        optimizer.zero_grad()
        step += 1
        last_loss = float(loss.detach().cpu().item())

    saved_path = save_training_checkpoint(model, output_dir, step=step, loss=last_loss)
    return {
        "resumed_from_step": start_step,
        "final_step": step,
        "final_loss": round(last_loss, 6),
        "checkpoint_dir": str(saved_path),
    }
