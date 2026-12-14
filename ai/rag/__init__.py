"""Grounded RAG Assistant, prompt-injection defense, and multi-document comparison."""

from ai.rag.assistant import (
    ComparisonReport,
    RAGAnswer,
    RetrievedChunk,
    answer_grounded_question,
    compare_documents,
    sanitize_untrusted_text,
)

__all__ = [
    "ComparisonReport",
    "RAGAnswer",
    "RetrievedChunk",
    "answer_grounded_question",
    "compare_documents",
    "sanitize_untrusted_text",
]
