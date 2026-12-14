"""Hierarchical Document Summarization Engine with checkpointing, citations, and fact checks."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ai.chunking.semantic_chunker import DocumentChunk, chunk_document
from ai.inference.summarizer import BaseSummarizer, ExtractiveSummarizer, SummarizationParams
from ai.multilingual.language import detect_language
from ai.parsers.document_parser import ParsedDocument
from ai.summarization.insights import DocumentInsights, extract_document_insights

_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

SUPPORTED_MODES = {
    "quick",
    "standard",
    "detailed",
    "bullet_points",
    "executive",
    "section_by_section",
    "extractive",
    "abstractive",
}

LENGTH_BUDGETS = {
    "short": (35, 90),
    "medium": (70, 180),
    "long": (130, 320),
}

StageCallback = Callable[[str, str], None]


@dataclass(slots=True)
class SummaryRequest:
    mode: str = "standard"
    length: str = "medium"
    output_format: str = "structured"  # paragraph | bullets | structured
    source_language: str = "auto"
    output_language: str = "original"
    focus_sections: list[str] = field(default_factory=list)
    include_insights: bool = True
    include_citations: bool = True
    chunk_max_words: int = 280
    chunk_overlap_words: int = 40


@dataclass(slots=True)
class SourceCitation:
    chunk_index: int
    section_title: str
    page_start: int
    page_end: int
    excerpt: str


@dataclass(slots=True)
class SectionSummaryResult:
    section_title: str
    page_start: int
    page_end: int
    summary: str
    citations: list[SourceCitation] = field(default_factory=list)


@dataclass(slots=True)
class FactCheckReport:
    consistency_score: float
    verified_numbers: list[str]
    unverified_numbers: list[str]


@dataclass(slots=True)
class HierarchicalSummaryOutput:
    document_title: str
    detected_language: str
    output_language: str
    mode: str
    model_name: str
    overall_summary: str
    main_takeaways: list[str]
    section_summaries: list[SectionSummaryResult]
    citations: list[SourceCitation]
    fact_check: FactCheckReport
    insights: DocumentInsights | None
    chunks: list[DocumentChunk]

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_title": self.document_title,
            "detected_language": self.detected_language,
            "output_language": self.output_language,
            "mode": self.mode,
            "model_name": self.model_name,
            "overall_summary": self.overall_summary,
            "main_takeaways": self.main_takeaways,
            "section_summaries": [
                {
                    "section_title": s.section_title,
                    "page_start": s.page_start,
                    "page_end": s.page_end,
                    "summary": s.summary,
                    "citations": [asdict(c) for c in s.citations],
                }
                for s in self.section_summaries
            ],
            "citations": [asdict(c) for c in self.citations],
            "fact_check": asdict(self.fact_check),
            "insights": self.insights.to_dict() if self.insights else None,
            "chunk_count": len(self.chunks),
        }


def verify_factual_consistency(summary_text: str, chunks: list[DocumentChunk]) -> FactCheckReport:
    """Verify numerical claims in the summary against the original document chunks."""
    source_numbers: set[str] = set()
    for ch in chunks:
        source_numbers.update(_NUMBER_RE.findall(ch.text))

    summary_numbers = sorted(set(_NUMBER_RE.findall(summary_text)))
    if not summary_numbers:
        return FactCheckReport(consistency_score=1.0, verified_numbers=[], unverified_numbers=[])

    verified = [n for n in summary_numbers if n in source_numbers]
    unverified = [n for n in summary_numbers if n not in source_numbers]
    score = round(len(verified) / len(summary_numbers), 4)
    return FactCheckReport(
        consistency_score=score,
        verified_numbers=verified,
        unverified_numbers=unverified,
    )


def _format_summary_output(text: str, mode: str, output_format: str) -> tuple[str, list[str]]:
    sentences = [s.strip() for s in _SENTENCE_RE.split(text.strip()) if len(s.strip()) > 10]
    takeaways = sentences[:5] if sentences else ([text.strip()] if text.strip() else [])

    if mode == "bullet_points" or output_format == "bullets":
        formatted = "\n".join(f"- {s}" for s in takeaways)
        return formatted, takeaways
    if mode == "quick":
        return " ".join(sentences[:2]) if sentences else text.strip(), takeaways[:3]
    return text.strip(), takeaways


class HierarchicalSummarizationEngine:
    """End-to-end hierarchical summarization pipeline with checkpointing and real stage status."""

    def __init__(self, summarizer: BaseSummarizer | None = None) -> None:
        self.summarizer = summarizer or ExtractiveSummarizer()

    def process(
        self,
        doc: ParsedDocument,
        request: SummaryRequest | None = None,
        checkpoint_path: Path | None = None,
        on_stage: StageCallback | None = None,
    ) -> HierarchicalSummaryOutput:
        req = request or SummaryRequest()
        mode = req.mode.lower().strip()
        if mode not in SUPPORTED_MODES:
            raise ValueError(f"Unsupported summary mode: {mode}")

        def _emit(stage: str, status: str) -> None:
            if on_stage:
                on_stage(stage, status)

        # Stage 1: Language detection
        _emit("detecting_language", "processing")
        detected_lang = (
            detect_language(doc.full_text)
            if req.source_language == "auto"
            else req.source_language.lower()
        )
        out_lang = detected_lang if req.output_language == "original" else req.output_language.lower()
        _emit("detecting_language", "completed")

        # Stage 2: Structure analysis (optional focus section filtering)
        _emit("analyzing_structure", "processing")
        working_doc = doc
        if req.focus_sections:
            focus_lower = {f.lower().strip() for f in req.focus_sections}
            filtered = [
                s for s in doc.sections if any(f in s.title.lower() for f in focus_lower)
            ]
            if filtered:
                working_doc = ParsedDocument(
                    title=doc.title,
                    file_type=doc.file_type,
                    pages=doc.pages,
                    sections=filtered,
                )
        _emit("analyzing_structure", "completed")

        # Stage 3: Semantic chunking
        _emit("chunking", "processing")
        chunks = chunk_document(
            working_doc,
            max_words=req.chunk_max_words,
            overlap_words=req.chunk_overlap_words,
        )
        _emit("chunking", "completed")

        # Stage 4: Chunk summarization with optional checkpointing
        _emit("summarizing", "processing")
        min_len, max_len = LENGTH_BUDGETS.get(req.length.lower(), LENGTH_BUDGETS["medium"])
        if mode == "quick":
            min_len, max_len = 20, 60
        elif mode == "detailed":
            min_len, max_len = 110, 260

        chunk_params = SummarizationParams(
            min_length=max(20, min_len // 2),
            max_length=max(60, max_len // 2),
            language=out_lang,
            mode=mode,
        )

        cached_chunk_summaries: dict[str, str] = {}
        if checkpoint_path and checkpoint_path.is_file():
            cached_chunk_summaries = json.loads(checkpoint_path.read_text(encoding="utf-8"))

        chunk_summaries: list[tuple[DocumentChunk, str]] = []
        for ch in chunks:
            key = str(ch.chunk_index)
            if key in cached_chunk_summaries:
                ch_sum = cached_chunk_summaries[key]
            else:
                res = self.summarizer.summarize(ch.text, params=chunk_params)
                ch_sum = res.summary
                cached_chunk_summaries[key] = ch_sum
                if checkpoint_path:
                    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
                    checkpoint_path.write_text(
                        json.dumps(cached_chunk_summaries, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
            chunk_summaries.append((ch, ch_sum))
        _emit("summarizing", "completed")

        # Stage 5: Hierarchical aggregation (section level -> document level)
        _emit("aggregating", "processing")
        by_section: dict[str, list[tuple[DocumentChunk, str]]] = {}
        for ch, ch_sum in chunk_summaries:
            by_section.setdefault(ch.section_title, []).append((ch, ch_sum))

        section_results: list[SectionSummaryResult] = []
        all_citations: list[SourceCitation] = []
        agg_params = SummarizationParams(
            min_length=min_len,
            max_length=max_len,
            language=out_lang,
            mode=mode,
        )

        for sec_title, items in by_section.items():
            combined = " ".join(s for _, s in items if s)
            sec_res = (
                self.summarizer.summarize(combined, params=agg_params).summary
                if len(items) > 1
                else combined
            )
            sec_citations = [
                SourceCitation(
                    chunk_index=ch.chunk_index,
                    section_title=ch.section_title,
                    page_start=ch.page_start,
                    page_end=ch.page_end,
                    excerpt=ch.text[:220],
                )
                for ch, _ in items
            ]
            if req.include_citations:
                all_citations.extend(sec_citations)
            section_results.append(
                SectionSummaryResult(
                    section_title=sec_title,
                    page_start=min(ch.page_start for ch, _ in items),
                    page_end=max(ch.page_end for ch, _ in items),
                    summary=sec_res,
                    citations=sec_citations if req.include_citations else [],
                )
            )

        doc_combined = " ".join(s.summary for s in section_results if s.summary)
        raw_overall = (
            self.summarizer.summarize(doc_combined, params=agg_params).summary
            if len(section_results) > 1
            else doc_combined
        )
        overall_summary, main_takeaways = _format_summary_output(
            raw_overall, mode=mode, output_format=req.output_format
        )
        _emit("aggregating", "completed")

        # Stage 6: Fact & consistency check + Insights
        _emit("checking_facts", "processing")
        fact_check = verify_factual_consistency(overall_summary, chunks)
        insights = extract_document_insights(working_doc) if req.include_insights else None
        _emit("checking_facts", "completed")

        _emit("finalizing", "completed")
        return HierarchicalSummaryOutput(
            document_title=doc.title,
            detected_language=detected_lang,
            output_language=out_lang,
            mode=mode,
            model_name=self.summarizer.model_name,
            overall_summary=overall_summary,
            main_takeaways=main_takeaways,
            section_summaries=section_results,
            citations=all_citations,
            fact_check=fact_check,
            insights=insights,
            chunks=chunks,
        )
