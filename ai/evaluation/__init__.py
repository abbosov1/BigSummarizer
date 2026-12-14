"""Evaluation metrics and benchmark harness for summarization models."""

from ai.evaluation.metrics import (
    BenchmarkSample,
    EvaluationReport,
    compute_compression_ratio,
    compute_number_preservation,
    compute_repetition_rate,
    compute_rouge,
    compute_semantic_similarity,
    evaluate_summarizer,
)

__all__ = [
    "BenchmarkSample",
    "EvaluationReport",
    "compute_compression_ratio",
    "compute_number_preservation",
    "compute_repetition_rate",
    "compute_rouge",
    "compute_semantic_similarity",
    "evaluate_summarizer",
]
