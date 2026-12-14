"""Phase 5 — Multi-format parsers, SSRF protection, chunking, insights, and hierarchical summarization tests."""

from io import BytesIO
from pathlib import Path

import pymupdf
import pytest
from docx import Document as DocxDocument

from ai.multilingual.language import detect_language
from ai.parsers.document_parser import SSRFError, parse_document_bytes, validate_url_ssrf
from ai.summarization.engine import (
    SUPPORTED_MODES,
    HierarchicalSummarizationEngine,
    SummaryRequest,
)


def _build_multipage_pdf(num_pages: int = 10) -> bytes:
    doc = pymupdf.open()
    for i in range(1, num_pages + 1):
        page = doc.new_page()
        section = f"{i}. Section {i} Research Findings\n\n"
        body = (
            f"In 2025, Meridian Research Labs analyzed {i * 150} energy storage units across Europe. "
            f"Battery efficiency improved by {10 + i}% while outage risk dropped significantly. "
            'The lead scientist stated: "Hierarchical analysis preserves exact numerical evidence across long reports." '
            "A major challenge remains grid intermittency during evening peak hours; "
            "the recommended solution is deploying modular storage facilities.\n\n"
        ) * 2
        page.insert_textbox(pymupdf.Rect(50, 50, 540, 760), section + body, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def _build_docx() -> bytes:
    doc = DocxDocument()
    doc.add_heading("Executive Overview", level=1)
    doc.add_paragraph(
        "In Q4 2025, Vertex Analytics grew annual recurring revenue by 32% to $48 million."
    )
    doc.add_heading("Technical Architecture", level=2)
    doc.add_paragraph(
        "The platform runs on PostgreSQL with pgvector and local open-weight models with zero paid APIs."
    )
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_parsers_pdf_docx_md_html():
    pdf_doc = parse_document_bytes(_build_multipage_pdf(10), "annual_report.pdf")
    assert pdf_doc.page_count == 10
    assert len(pdf_doc.sections) >= 10

    docx_doc = parse_document_bytes(_build_docx(), "brief.docx")
    assert docx_doc.file_type == "docx"
    assert len(docx_doc.sections) == 2

    md_doc = parse_document_bytes(
        b"# Intro\nOpen source AI.\n## Results\nAccuracy reached 94%.", "notes.md"
    )
    assert len(md_doc.sections) == 2

    html_doc = parse_document_bytes(
        b"<html><head><title>News</title></head><body><script>evil()</script><h1>Headline</h1><p>Growth hit 25% in 2025.</p></body></html>",
        "article.html",
    )
    assert "evil" not in html_doc.full_text
    assert "25%" in html_doc.full_text


def test_ssrf_url_validation_blocks_internal_targets():
    blocked = [
        "file:///etc/passwd",
        "http://127.0.0.1:8000/admin",
        "http://localhost/secret",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/",
        "http://[::1]/",
    ]
    for url in blocked:
        with pytest.raises(SSRFError):
            validate_url_ssrf(url)


def test_multilingual_language_detection():
    assert detect_language("This research paper evaluates hierarchical summarization accuracy in 2025.") == "en"
    assert detect_language("O'zbekistonda 2025 yilda hujjatlar tahlili bo'yicha yangi hisobot tayyorlandi.") == "uz"
    assert detect_language("В 2025 году исследователи провели анализ длинных технических отчетов.") == "ru"


def test_hierarchical_engine_modes_citations_insights_and_checkpoint(tmp_path: Path):
    pdf_doc = parse_document_bytes(_build_multipage_pdf(10), "long_research.pdf")
    engine = HierarchicalSummarizationEngine()

    stages: list[tuple[str, str]] = []
    ckpt_file = tmp_path / "chunk_ckpt.json"

    out = engine.process(
        pdf_doc,
        request=SummaryRequest(mode="executive", length="medium", include_insights=True),
        checkpoint_path=ckpt_file,
        on_stage=lambda s, st: stages.append((s, st)),
    )

    assert out.detected_language == "en"
    assert out.overall_summary
    assert len(out.section_summaries) >= 10
    assert len(out.citations) >= 10
    assert out.fact_check.consistency_score == 1.0
    assert out.insights is not None
    assert len(out.insights.statistics) > 0
    assert len(out.insights.dates) > 0
    assert len(out.insights.quotes) > 0
    assert ("finalizing", "completed") in stages
    assert ckpt_file.is_file()

    # Verify resuming from checkpoint succeeds cleanly across all 8 modes
    for mode in SUPPORTED_MODES:
        res = engine.process(
            pdf_doc,
            request=SummaryRequest(mode=mode, include_insights=False),
            checkpoint_path=ckpt_file,
        )
        assert res.overall_summary
