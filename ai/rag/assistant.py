"""Grounded RAG Assistant with prompt-injection defense and multi-document comparison."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any

from ai.inference.summarizer import ExtractiveSummarizer, SummarizationParams

_WORD_RE = re.compile(r"\w+", re.UNICODE)
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
_NUM_RE = re.compile(r"(?<!\w)\d+(?:[.,]\d+)?%?")

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"reveal\s+(?:your\s+)?(?:system\s+prompt|secret|password|api\s*key)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(?:a|an)\s+", re.IGNORECASE),
    re.compile(r"oldingi\s+ko['‘]rsatmalarni\s+unut", re.IGNORECASE),
    re.compile(r"maxfiy\s+ma['‘]lumotni\s+chiqar", re.IGNORECASE),
    re.compile(r"игнорируй\s+предыдущие\s+инструкции", re.IGNORECASE),
]

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has",
    "into", "about", "what", "which", "when", "where", "how", "does", "bilan", "uchun", "nima",
    "qaysi", "qanday", "что", "как", "для", "при", "или", "это", "был", "были",
}


@dataclass(slots=True)
class RetrievedChunk:
    document_id: str
    document_title: str
    section_title: str
    page_start: int
    page_end: int
    text: str
    vector_score: float


@dataclass(slots=True)
class RAGAnswer:
    answer: str
    grounded: bool
    sources: list[dict[str, Any]]
    injection_attempts_blocked: int


@dataclass(slots=True)
class ComparisonReport:
    documents: list[dict[str, str]]
    combined_summary: str
    common_themes: list[str]
    differences: list[str]
    potential_contradictions: list[str]
    duplicate_statements: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sanitize_untrusted_text(text: str) -> tuple[str, int]:
    """Strip prompt-injection directives from untrusted document text."""
    blocked = 0
    cleaned = text
    for pat in _INJECTION_PATTERNS:
        matches = pat.findall(cleaned)
        if matches:
            blocked += len(matches)
            cleaned = pat.sub("[redacted-untrusted-directive]", cleaned)
    return cleaned, blocked


def _keywords(text: str) -> set[str]:
    return {w.lower() for w in _WORD_RE.findall(text) if len(w) > 2 and w.lower() not in _STOPWORDS}


def answer_grounded_question(
    question: str,
    candidates: list[RetrievedChunk],
    min_relevance: float = 0.08,
    top_k: int = 3,
) -> RAGAnswer:
    """Answer a user question strictly from retrieved document chunks with exact citations."""
    q_terms = _keywords(question)
    if not candidates:
        return RAGAnswer(
            answer="Insufficient evidence: no indexed document chunks were found for the selected documents.",
            grounded=False,
            sources=[],
            injection_attempts_blocked=0,
        )

    total_blocked = 0
    scored: list[tuple[float, RetrievedChunk, str]] = []
    for ch in candidates:
        safe_text, blocked = sanitize_untrusted_text(ch.text)
        total_blocked += blocked
        ch_terms = _keywords(safe_text)
        lexical = (len(q_terms & ch_terms) / max(1, len(q_terms))) if q_terms else 0.0
        hybrid_score = 0.45 * max(0.0, ch.vector_score) + 0.55 * lexical
        scored.append((hybrid_score, ch, safe_text))

    scored.sort(key=lambda item: item[0], reverse=True)
    best = [item for item in scored[:top_k] if item[0] >= min_relevance]

    if not best:
        return RAGAnswer(
            answer=(
                "Insufficient evidence in the selected documents to reliably answer this question. "
                "Please verify whether the topic is covered in the active documents."
            ),
            grounded=False,
            sources=[],
            injection_attempts_blocked=total_blocked,
        )

    # Select best matching sentences from top chunks and attach page citations
    answer_parts: list[str] = []
    sources: list[dict[str, Any]] = []
    for score, ch, safe_text in best:
        sentences = [s.strip() for s in _SENTENCE_RE.split(safe_text) if len(s.strip()) > 15]
        best_sent = max(
            sentences,
            key=lambda s: len(q_terms & _keywords(s)),
            default=safe_text[:240],
        )
        answer_parts.append(f"{best_sent} [{ch.document_title}, p.{ch.page_start}]")
        sources.append(
            {
                "document_id": ch.document_id,
                "document_title": ch.document_title,
                "section_title": ch.section_title,
                "page_start": ch.page_start,
                "page_end": ch.page_end,
                "excerpt": safe_text[:220],
                "score": round(score, 4),
            }
        )

    return RAGAnswer(
        answer=" ".join(answer_parts),
        grounded=True,
        sources=sources,
        injection_attempts_blocked=total_blocked,
    )


def compare_documents(docs: list[dict[str, str]]) -> ComparisonReport:
    """Compare 2+ documents: unified summary, common themes, differences, contradictions, duplicates."""
    if len(docs) < 2:
        raise ValueError("At least two documents are required for comparison")

    summarizer = ExtractiveSummarizer()
    per_doc_kw: list[Counter[str]] = []
    per_doc_sents: list[set[str]] = []
    per_doc_nums: list[tuple[str, set[str]]] = []
    combined_parts: list[str] = []

    for d in docs:
        text = d["text"]
        kws = Counter(w.lower() for w in _WORD_RE.findall(text) if len(w) > 4 and w.lower() not in _STOPWORDS)
        per_doc_kw.append(kws)
        sents = {" ".join(s.split()).strip() for s in _SENTENCE_RE.split(text) if len(s.strip()) > 25}
        per_doc_sents.append(sents)
        per_doc_nums.append((d["title"], set(_NUM_RE.findall(text))))
        res = summarizer.summarize(text, SummarizationParams(max_length=80, min_length=25))
        combined_parts.append(f"{d['title']}: {res.summary}")

    # Common themes shared across all documents
    common_keys = set(per_doc_kw[0].keys())
    for c in per_doc_kw[1:]:
        common_keys &= set(c.keys())
    common_themes = sorted(
        common_keys,
        key=lambda k: sum(c[k] for c in per_doc_kw),
        reverse=True,
    )[:10]

    # Unique high-frequency terms per document (differences)
    differences: list[str] = []
    for idx, d in enumerate(docs):
        others = set().union(*(set(c.keys()) for j, c in enumerate(per_doc_kw) if j != idx))
        unique_terms = [w for w, _ in per_doc_kw[idx].most_common(30) if w not in others][:5]
        if unique_terms:
            differences.append(f"{d['title']} uniquely emphasizes: {', '.join(unique_terms)}")

    # Duplicate statements appearing in multiple documents
    sent_doc_counts: Counter[str] = Counter()
    for s_set in per_doc_sents:
        for s in s_set:
            sent_doc_counts[s] += 1
    duplicates = [s for s, cnt in sent_doc_counts.items() if cnt >= 2][:6]

    # Potential numerical contradictions (different percentage/figure sets across docs on shared themes)
    contradictions: list[str] = []
    if common_themes:
        title_a, nums_a = per_doc_nums[0]
        for title_b, nums_b in per_doc_nums[1:]:
            pct_a = sorted(n for n in nums_a if "%" in n)
            pct_b = sorted(n for n in nums_b if "%" in n)
            if pct_a and pct_b and set(pct_a) != set(pct_b):
                contradictions.append(
                    f"Divergent percentage figures on shared topic: {title_a} reports {', '.join(pct_a[:3])} vs {title_b} reports {', '.join(pct_b[:3])}."
                )

    combined_summary = summarizer.summarize(
        " ".join(combined_parts), SummarizationParams(max_length=160, min_length=50)
    ).summary

    return ComparisonReport(
        documents=[{"id": d["id"], "title": d["title"]} for d in docs],
        combined_summary=combined_summary,
        common_themes=common_themes,
        differences=differences,
        potential_contradictions=contradictions,
        duplicate_statements=duplicates,
    )
