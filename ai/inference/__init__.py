"""Model inference wrappers with RAM-safe LRU lifecycle management."""

from ai.inference.summarizer import (
    BaseSummarizer,
    ExtractiveSummarizer,
    HuggingFaceSummarizer,
    SummarizationParams,
    SummarizationResult,
    detect_device,
)

__all__ = [
    "BaseSummarizer",
    "ExtractiveSummarizer",
    "HuggingFaceSummarizer",
    "SummarizationParams",
    "SummarizationResult",
    "detect_device",
]
