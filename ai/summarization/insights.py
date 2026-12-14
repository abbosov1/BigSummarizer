"""Key insights, named entities, dates, statistics, quotes, and terminology extraction."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

from ai.parsers.document_parser import ParsedDocument

_DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}|(?:19|20)\d{2}(?:\s*(?:yilda|yil|год[ау]?|Q[1-4]))?)\b",
    re.IGNORECASE,
)
_STAT_RE = re.compile(
    r"(?<!\w)(?:\$?\d+(?:[.,]\d+)?(?:\s*%|\s*(?:percent|foiz|процент(?:ов|а)?|million|billion|milliard|млн|млрд|MW|GWh|GB|TB|USD|EUR)\b))",
    re.IGNORECASE,
)
_QUOTE_RE = re.compile(r'["«“]([^"»”]{20,240})["»”]')
_ENTITY_RE = re.compile(r"\b([A-ZА-ЯЁ][a-zа-яё]+(?:[ ]+[A-ZА-ЯЁ][a-zа-яё]+){1,3})\b")
_ACRONYM_RE = re.compile(r"\b([A-Z]{2,6})\b")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

_PROBLEM_CUES = ("challenge", "problem", "risk", "bottleneck", "issue", "muammo", "xavf", "проблема", "риск")
_SOLUTION_CUES = ("solution", "address", "mitigate", "improve", "yechim", "hal qilish", "решение", "снижает")
_STOP_ENTITIES = {"The", "This", "That", "These", "Those", "In", "On", "For", "During", "Between"}


@dataclass(slots=True)
class InsightItem:
    category: str  # fact | date | statistic | argument | problem_solution | quote | terminology
    text: str
    page_number: int


@dataclass(slots=True)
class EntityItem:
    name: str
    entity_type: str  # ORG_OR_PERSON | ACRONYM
    mentions: int
    pages: list[int] = field(default_factory=list)


@dataclass(slots=True)
class DocumentInsights:
    facts: list[InsightItem]
    dates: list[InsightItem]
    statistics: list[InsightItem]
    arguments: list[InsightItem]
    problems_solutions: list[InsightItem]
    quotes: list[InsightItem]
    terminology: list[InsightItem]
    entities: list[EntityItem]

    def to_dict(self) -> dict[str, Any]:
        return {
            "facts": [asdict(i) for i in self.facts],
            "dates": [asdict(i) for i in self.dates],
            "statistics": [asdict(i) for i in self.statistics],
            "arguments": [asdict(i) for i in self.arguments],
            "problems_solutions": [asdict(i) for i in self.problems_solutions],
            "quotes": [asdict(i) for i in self.quotes],
            "terminology": [asdict(i) for i in self.terminology],
            "entities": [asdict(e) for e in self.entities],
        }


def extract_document_insights(doc: ParsedDocument, max_per_category: int = 12) -> DocumentInsights:
    """Extract structured, page-grounded insights and entities from a ParsedDocument."""
    facts: list[InsightItem] = []
    dates: list[InsightItem] = []
    statistics: list[InsightItem] = []
    arguments: list[InsightItem] = []
    problems_solutions: list[InsightItem] = []
    quotes: list[InsightItem] = []
    term_counts: Counter[str] = Counter()
    term_pages: dict[str, int] = {}
    entity_counts: Counter[str] = Counter()
    entity_pages: dict[str, set[int]] = {}

    seen_dates: set[str] = set()
    seen_stats: set[str] = set()

    for page in doc.pages:
        pnum = page.page_number
        text = page.text

        for m in _DATE_RE.findall(text):
            key = m.strip()
            if key not in seen_dates and len(dates) < max_per_category:
                seen_dates.add(key)
                dates.append(InsightItem("date", key, pnum))

        for m in _STAT_RE.findall(text):
            key = m.strip()
            if key not in seen_stats and len(statistics) < max_per_category:
                seen_stats.add(key)
                statistics.append(InsightItem("statistic", key, pnum))

        for q in _QUOTE_RE.findall(text):
            if len(quotes) < max_per_category:
                quotes.append(InsightItem("quote", q.strip(), pnum))

        for ent in _ENTITY_RE.findall(text):
            first_word = ent.split()[0]
            if first_word in _STOP_ENTITIES:
                continue
            entity_counts[ent] += 1
            entity_pages.setdefault(ent, set()).add(pnum)

        for acr in _ACRONYM_RE.findall(text):
            if acr not in {"THE", "AND", "FOR", "WITH", "PDF", "TXT"}:
                term_counts[acr] += 1
                term_pages.setdefault(acr, pnum)

        for sent in _SENTENCE_RE.split(text):
            s = " ".join(sent.split()).strip()
            if len(s) < 30:
                continue
            low = s.lower()
            if any(ch.isdigit() for ch in s) and len(facts) < max_per_category:
                facts.append(InsightItem("fact", s, pnum))
            if (any(c in low for c in _PROBLEM_CUES) or any(c in low for c in _SOLUTION_CUES)) and (
                len(problems_solutions) < max_per_category
            ):
                problems_solutions.append(InsightItem("problem_solution", s, pnum))
            elif any(w in low for w in ("shows", "demonstrates", "concludes", "ko'rsat", "показал", "вывод")) and (
                len(arguments) < max_per_category
            ):
                arguments.append(InsightItem("argument", s, pnum))

    terminology = [
        InsightItem("terminology", term, term_pages[term])
        for term, _ in term_counts.most_common(max_per_category)
    ]
    entities = [
        EntityItem(
            name=name,
            entity_type="ORG_OR_PERSON",
            mentions=count,
            pages=sorted(entity_pages[name]),
        )
        for name, count in entity_counts.most_common(max_per_category)
    ]

    return DocumentInsights(
        facts=facts,
        dates=dates,
        statistics=statistics,
        arguments=arguments,
        problems_solutions=problems_solutions,
        quotes=quotes,
        terminology=terminology,
        entities=entities,
    )
