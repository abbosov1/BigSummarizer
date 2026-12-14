"""Config-driven Model Router selecting optimal local models per language, mode, and hardware."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ai.inference.summarizer import BaseSummarizer, ExtractiveSummarizer, HuggingFaceSummarizer

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "configs" / "models.yaml"


@dataclass(slots=True)
class ModelRoute:
    backend: str  # "extractive" | "huggingface"
    model_name: str
    reason: str


class ModelRouter:
    """Routes summarization requests to benchmark-approved local models."""

    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        with self.config_path.open("r", encoding="utf-8") as fh:
            self.config: dict[str, Any] = yaml.safe_load(fh)

    def select_route(
        self,
        language: str = "en",
        mode: str = "standard",
        input_words: int = 500,
        prefer_fast_cpu: bool = True,
    ) -> ModelRoute:
        mode_norm = mode.lower().strip()
        lang_norm = language.lower().strip()

        if mode_norm == "extractive":
            return ModelRoute(
                backend="extractive",
                model_name="extractive-tfidf-v1",
                reason="Explicit extractive mode requested",
            )

        routes = self.config.get("routing", {})
        if lang_norm in {"uz", "ru"}:
            entry = routes.get("multilingual", {})
            return ModelRoute(
                backend=entry.get("backend", "extractive"),
                model_name=entry.get("model_name", "extractive-tfidf-v1"),
                reason=f"Multilingual route selected for language={lang_norm}",
            )

        if input_words > int(routes.get("long_doc_word_threshold", 4000)) and not prefer_fast_cpu:
            entry = routes.get("english_long", {})
            return ModelRoute(
                backend=entry.get("backend", "huggingface"),
                model_name=entry.get("model_name", "allenai/led-base-16384"),
                reason="Long English document route",
            )

        slot = "english_cpu_fast" if prefer_fast_cpu else "english_quality"
        entry = routes.get(slot, {})
        return ModelRoute(
            backend=entry.get("backend", "extractive"),
            model_name=entry.get("model_name", "extractive-tfidf-v1"),
            reason=f"English route ({slot}) selected",
        )

    def build_summarizer(self, route: ModelRoute, offline: bool | None = None) -> BaseSummarizer:
        if route.backend == "extractive":
            return ExtractiveSummarizer(model_name=route.model_name)
        return HuggingFaceSummarizer(model_name=route.model_name, offline=offline)
