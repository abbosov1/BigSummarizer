"""Unified summarization inference backends (CPU/GPU & offline-capable)."""

from __future__ import annotations

import gc
import math
import os
import re
import time
from abc import ABC, abstractmethod
from collections import Counter, OrderedDict
from dataclasses import dataclass
from typing import Any

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"\w+", re.UNICODE)


def detect_device(preferred: str = "auto") -> str:
    """Detect optimal inference device while respecting explicit overrides."""
    if preferred != "auto":
        return preferred
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except ImportError:
        pass
    return "cpu"


@dataclass(slots=True)
class SummarizationParams:
    max_length: int = 160
    min_length: int = 40
    num_beams: int = 2
    language: str = "en"
    mode: str = "standard"


@dataclass(slots=True)
class SummarizationResult:
    summary: str
    model_name: str
    latency_seconds: float
    input_words: int
    output_words: int


class BaseSummarizer(ABC):
    """Abstract interface implemented by all local summarization backends."""

    model_name: str

    @abstractmethod
    def summarize(self, text: str, params: SummarizationParams | None = None) -> SummarizationResult:
        """Generate a summary for the given input text."""

    def unload(self) -> None:
        """Release model weights from memory if applicable."""


class ExtractiveSummarizer(BaseSummarizer):
    """Fast, deterministic, zero-weight TF-IDF + position extractive summarizer.

    Serves both as the dedicated `extractive` summary mode and as an offline-always
    baseline in benchmarks.
    """

    def __init__(self, model_name: str = "extractive-tfidf-v1") -> None:
        self.model_name = model_name

    def summarize(self, text: str, params: SummarizationParams | None = None) -> SummarizationResult:
        t0 = time.perf_counter()
        params = params or SummarizationParams()
        cleaned = " ".join(text.split())
        if not cleaned:
            return SummarizationResult("", self.model_name, 0.0, 0, 0)

        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(cleaned) if len(s.strip()) > 15]
        if len(sentences) <= 2:
            out = cleaned
            return SummarizationResult(
                summary=out,
                model_name=self.model_name,
                latency_seconds=time.perf_counter() - t0,
                input_words=len(cleaned.split()),
                output_words=len(out.split()),
            )

        tokenized = [
            [w.lower() for w in _WORD_RE.findall(sent) if len(w) > 2] for sent in sentences
        ]
        doc_freq: Counter[str] = Counter()
        for tokens in tokenized:
            for token in set(tokens):
                doc_freq[token] += 1

        num_sents = len(sentences)
        scores: list[tuple[float, int]] = []
        for idx, tokens in enumerate(tokenized):
            if not tokens:
                scores.append((0.0, idx))
                continue
            tf = Counter(tokens)
            tfidf_sum = sum(
                (count / len(tokens)) * math.log((num_sents + 1) / (doc_freq[w] + 1))
                for w, count in tf.items()
            )
            # Slight positional boost for opening and concluding sentences
            pos_boost = 1.15 if idx == 0 else (1.08 if idx == num_sents - 1 else 1.0)
            # Slight boost for sentences containing quantitative facts
            num_boost = 1.08 if any(ch.isdigit() for ch in sentences[idx]) else 1.0
            scores.append((tfidf_sum * pos_boost * num_boost, idx))

        ranked_indices = [idx for _, idx in sorted(scores, key=lambda item: item[0], reverse=True)]
        target_words = max(params.min_length, min(params.max_length, int(len(cleaned.split()) * 0.45)))

        selected: list[int] = []
        word_budget = 0
        for idx in ranked_indices:
            sent_words = len(sentences[idx].split())
            if selected and word_budget + sent_words > target_words:
                continue
            selected.append(idx)
            word_budget += sent_words
            if word_budget >= target_words:
                break

        selected.sort()
        summary = " ".join(sentences[idx] for idx in selected)
        return SummarizationResult(
            summary=summary,
            model_name=self.model_name,
            latency_seconds=time.perf_counter() - t0,
            input_words=len(cleaned.split()),
            output_words=len(summary.split()),
        )


class _ModelCache:
    """Process-wide LRU cache preventing OOM on modest-RAM hosts."""

    def __init__(self, max_models: int = 1) -> None:
        self.max_models = max(1, max_models)
        self._items: OrderedDict[str, tuple[Any, Any]] = OrderedDict()

    def get(self, key: str) -> tuple[Any, Any] | None:
        if key not in self._items:
            return None
        self._items.move_to_end(key)
        return self._items[key]

    def put(self, key: str, value: tuple[Any, Any]) -> None:
        if key in self._items:
            self._items.move_to_end(key)
            self._items[key] = value
            return
        while len(self._items) >= self.max_models:
            _, evicted = self._items.popitem(last=False)
            del evicted
            gc.collect()
        self._items[key] = value

    def remove(self, key: str) -> None:
        if key in self._items:
            del self._items[key]
            gc.collect()


_GLOBAL_MODEL_CACHE = _ModelCache(max_models=int(os.getenv("AI_MAX_LOADED_MODELS", "1")))


class HuggingFaceSummarizer(BaseSummarizer):
    """Local open-weight Hugging Face Seq2Seq summarizer (BART, DistilBART, LED, PEGASUS, mT5)."""

    def __init__(
        self,
        model_name: str,
        device: str = "auto",
        offline: bool | None = None,
        cpu_threads: int = 8,
    ) -> None:
        self.model_name = model_name
        self.device = detect_device(device)
        if offline is None:
            offline = os.getenv("AI_OFFLINE_MODE", "false").lower() == "true"
        self.offline = offline
        self.cpu_threads = cpu_threads

    def _load(self) -> tuple[Any, Any]:
        cached = _GLOBAL_MODEL_CACHE.get(self.model_name)
        if cached is not None:
            return cached

        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        if self.device == "cpu":
            torch.set_num_threads(min(self.cpu_threads, os.cpu_count() or 4))

        tokenizer = AutoTokenizer.from_pretrained(
            self.model_name,
            local_files_only=self.offline,
        )
        model = AutoModelForSeq2SeqLM.from_pretrained(
            self.model_name,
            local_files_only=self.offline,
        )
        model.to(self.device)
        model.eval()
        _GLOBAL_MODEL_CACHE.put(self.model_name, (tokenizer, model))
        return tokenizer, model

    def summarize(self, text: str, params: SummarizationParams | None = None) -> SummarizationResult:
        import torch

        t0 = time.perf_counter()
        params = params or SummarizationParams()
        cleaned = " ".join(text.split())
        if not cleaned:
            return SummarizationResult("", self.model_name, 0.0, 0, 0)

        tokenizer, model = self._load()
        max_input_tokens = min(getattr(tokenizer, "model_max_length", 1024), 4096)
        if max_input_tokens > 16384 or max_input_tokens <= 0:
            max_input_tokens = 1024

        prefix = "summarize: " if "t5" in self.model_name.lower() else ""
        inputs = tokenizer(
            prefix + cleaned,
            return_tensors="pt",
            truncation=True,
            max_length=max_input_tokens,
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        with torch.no_grad():
            output_ids = model.generate(
                **inputs,
                max_new_tokens=params.max_length,
                min_new_tokens=min(params.min_length, max(10, params.max_length - 10)),
                num_beams=params.num_beams,
                no_repeat_ngram_size=3,
                early_stopping=True,
            )

        summary = tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()
        return SummarizationResult(
            summary=summary,
            model_name=self.model_name,
            latency_seconds=time.perf_counter() - t0,
            input_words=len(cleaned.split()),
            output_words=len(summary.split()),
        )

    def unload(self) -> None:
        _GLOBAL_MODEL_CACHE.remove(self.model_name)
