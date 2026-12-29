"""Summarization quality, factual consistency, latency, and memory metrics."""

from __future__ import annotations

import os
import re
from dataclasses import asdict, dataclass
from typing import Any

import psutil

from ai.embeddings.embedder import BaseEmbedder, HashEmbedder
from ai.inference.summarizer import BaseSummarizer, SummarizationParams
from ai.rouge import ROUGE_PROTOCOL, ROUGE_UNICODE_VERSION, compute_rouge as compute_rouge

_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
_WORD_RE = re.compile(r"\w+", re.UNICODE)


@dataclass(slots=True)
class BenchmarkSample:
    sample_id: str
    language: str
    source_text: str
    reference_summary: str


@dataclass(slots=True)
class EvaluationReport:
    model_name: str
    num_samples: int
    rouge1: float
    rouge2: float
    rougeL: float
    semantic_similarity: float
    number_preservation: float
    compression_ratio: float
    repetition_rate: float
    avg_latency_seconds: float
    peak_rss_mb: float
    rouge_protocol: str = ROUGE_PROTOCOL
    rouge_unicode_version: str = ROUGE_UNICODE_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_compression_ratio(source: str, summary: str) -> float:
    src_words = max(1, len(source.split()))
    return len(summary.split()) / src_words


def compute_repetition_rate(summary: str, n: int = 3) -> float:
    tokens = _WORD_RE.findall(summary.lower())
    if len(tokens) < n:
        return 0.0
    ngrams = [tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]
    unique = len(set(ngrams))
    return 1.0 - (unique / len(ngrams))


def compute_number_preservation(source: str, summary: str) -> float:
    """Measure what fraction of numbers in the summary are grounded in the source text."""
    src_nums = set(_NUMBER_RE.findall(source))
    sum_nums = set(_NUMBER_RE.findall(summary))
    if not sum_nums:
        return 1.0
    grounded = len(sum_nums & src_nums)
    return grounded / len(sum_nums)


def compute_semantic_similarity(
    reference: str,
    prediction: str,
    embedder: BaseEmbedder | None = None,
) -> float:
    if not reference.strip() or not prediction.strip():
        return 0.0
    emb = embedder or HashEmbedder()
    vecs = emb.embed([reference, prediction])
    dot = sum(a * b for a, b in zip(vecs[0], vecs[1], strict=True))
    return max(0.0, min(1.0, float(dot)))


def evaluate_summarizer(
    summarizer: BaseSummarizer,
    samples: list[BenchmarkSample],
    params: SummarizationParams | None = None,
    embedder: BaseEmbedder | None = None,
) -> EvaluationReport:
    """Run a full benchmark over samples and return aggregated quality & resource metrics."""
    if not samples:
        raise ValueError("samples must not be empty")

    process = psutil.Process(os.getpid())
    peak_rss_mb = process.memory_info().rss / (1024 * 1024)

    r1_list: list[float] = []
    r2_list: list[float] = []
    rL_list: list[float] = []
    sim_list: list[float] = []
    num_list: list[float] = []
    comp_list: list[float] = []
    rep_list: list[float] = []
    lat_list: list[float] = []

    for sample in samples:
        res = summarizer.summarize(sample.source_text, params=params)
        rss_mb = process.memory_info().rss / (1024 * 1024)
        peak_rss_mb = max(peak_rss_mb, rss_mb)

        rouge = compute_rouge(res.summary, sample.reference_summary)
        r1_list.append(rouge["rouge1"])
        r2_list.append(rouge["rouge2"])
        rL_list.append(rouge["rougeL"])
        sim_list.append(compute_semantic_similarity(sample.reference_summary, res.summary, embedder))
        num_list.append(compute_number_preservation(sample.source_text, res.summary))
        comp_list.append(compute_compression_ratio(sample.source_text, res.summary))
        rep_list.append(compute_repetition_rate(res.summary))
        lat_list.append(res.latency_seconds)

    n = len(samples)
    return EvaluationReport(
        model_name=summarizer.model_name,
        num_samples=n,
        rouge1=round(sum(r1_list) / n, 4),
        rouge2=round(sum(r2_list) / n, 4),
        rougeL=round(sum(rL_list) / n, 4),
        semantic_similarity=round(sum(sim_list) / n, 4),
        number_preservation=round(sum(num_list) / n, 4),
        compression_ratio=round(sum(comp_list) / n, 4),
        repetition_rate=round(sum(rep_list) / n, 4),
        avg_latency_seconds=round(sum(lat_list) / n, 4),
        peak_rss_mb=round(peak_rss_mb, 2),
    )
