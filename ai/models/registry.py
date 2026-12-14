"""Versioned local Model Registry with strict benchmark-based promotion gating."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai.evaluation.metrics import EvaluationReport


@dataclass(slots=True)
class ModelVersion:
    model_id: str
    version: str
    base_model: str
    adapter_path: str | None
    license: str
    status: str  # "candidate" | "promoted" | "rejected"
    metrics: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass(slots=True)
class PromotionDecision:
    approved: bool
    reasons: list[str]
    rougeL_delta: float
    number_preservation_delta: float


def evaluate_promotion(
    baseline: EvaluationReport,
    candidate: EvaluationReport,
    min_rougeL_gain: float = 0.005,
    max_number_preservation_drop: float = 0.02,
    max_repetition_rate: float = 0.15,
) -> PromotionDecision:
    """Approve fine-tuned candidate ONLY if real metrics improve without factual regression."""
    reasons: list[str] = []
    rougeL_delta = round(candidate.rougeL - baseline.rougeL, 4)
    num_delta = round(candidate.number_preservation - baseline.number_preservation, 4)

    if rougeL_delta < min_rougeL_gain:
        reasons.append(
            f"ROUGE-L gain {rougeL_delta:+.4f} is below required +{min_rougeL_gain:.4f}"
        )
    if num_delta < -max_number_preservation_drop:
        reasons.append(
            f"Number preservation dropped by {num_delta:.4f} (max allowed -{max_number_preservation_drop:.4f})"
        )
    if candidate.repetition_rate > max_repetition_rate:
        reasons.append(
            f"Repetition rate {candidate.repetition_rate:.4f} exceeds max {max_repetition_rate:.4f}"
        )

    approved = len(reasons) == 0
    if approved:
        reasons.append(
            f"Candidate improved ROUGE-L by {rougeL_delta:+.4f} with factual consistency intact"
        )
    return PromotionDecision(
        approved=approved,
        reasons=reasons,
        rougeL_delta=rougeL_delta,
        number_preservation_delta=num_delta,
    )


class ModelRegistry:
    """JSON-backed local model registry tracking versions, adapters, and benchmark runs."""

    def __init__(self, registry_path: Path) -> None:
        self.registry_path = registry_path
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.registry_path.exists():
            self.registry_path.write_text("[]\n", encoding="utf-8")

    def list_versions(self) -> list[ModelVersion]:
        raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
        return [ModelVersion(**item) for item in raw]

    def register(self, entry: ModelVersion) -> ModelVersion:
        items = self.list_versions()
        items = [m for m in items if not (m.model_id == entry.model_id and m.version == entry.version)]
        items.append(entry)
        self.registry_path.write_text(
            json.dumps([asdict(m) for m in items], indent=2) + "\n",
            encoding="utf-8",
        )
        return entry

    def get_latest_promoted(self, model_id: str) -> ModelVersion | None:
        promoted = [m for m in self.list_versions() if m.model_id == model_id and m.status == "promoted"]
        return promoted[-1] if promoted else None
