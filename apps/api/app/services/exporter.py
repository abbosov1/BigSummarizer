"""Export Center generating structured PDF, DOCX, TXT, and Markdown summary reports."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from docx import Document as DocxDocument
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def build_markdown_export(payload: dict[str, Any]) -> bytes:
    lines = [
        f"# {payload['document_title']} — Summary Report",
        "",
        f"- **Mode:** `{payload['mode']}`",
        f"- **Language:** `{payload['output_language']}`",
        f"- **Model:** `{payload['model_name']}`",
        f"- **Factual Consistency:** `{payload.get('fact_check', {}).get('consistency_score', 1.0)}`",
        "",
        "## Overall Summary",
        "",
        payload["overall_summary"],
        "",
        "## Main Takeaways",
        "",
    ]
    for t in payload.get("main_takeaways", []):
        lines.append(f"- {t}")
    lines.append("")

    if payload.get("section_summaries"):
        lines.append("## Section-by-Section Summary")
        lines.append("")
        for sec in payload["section_summaries"]:
            lines.append(f"### {sec['section_title']} (p. {sec['page_start']}–{sec['page_end']})")
            lines.append("")
            lines.append(sec["summary_text"])
            lines.append("")

    if payload.get("citations"):
        lines.append("## Source Citations")
        lines.append("")
        for c in payload["citations"][:15]:
            lines.append(
                f"- **{c['section_title']}** (p. {c['page_start']}–{c['page_end']}): {c['excerpt'][:140]}..."
            )
        lines.append("")

    return "\n".join(lines).encode("utf-8")


def build_txt_export(payload: dict[str, Any]) -> bytes:
    md = build_markdown_export(payload).decode("utf-8")
    plain = md.replace("# ", "").replace("## ", "").replace("### ", "").replace("**", "").replace("`", "")
    return plain.encode("utf-8")


def build_docx_export(payload: dict[str, Any]) -> bytes:
    doc = DocxDocument()
    doc.add_heading(f"{payload['document_title']} — Summary Report", level=1)
    doc.add_paragraph(
        f"Mode: {payload['mode']} | Language: {payload['output_language']} | Model: {payload['model_name']}"
    )
    doc.add_heading("Overall Summary", level=2)
    doc.add_paragraph(payload["overall_summary"])

    if payload.get("main_takeaways"):
        doc.add_heading("Main Takeaways", level=2)
        for item in payload["main_takeaways"]:
            doc.add_paragraph(item, style="List Bullet")

    if payload.get("section_summaries"):
        doc.add_heading("Section-by-Section Summary", level=2)
        for sec in payload["section_summaries"]:
            doc.add_heading(
                f"{sec['section_title']} (p. {sec['page_start']}–{sec['page_end']})", level=3
            )
            doc.add_paragraph(sec["summary_text"])

    if payload.get("citations"):
        doc.add_heading("Source Citations", level=2)
        for c in payload["citations"][:15]:
            doc.add_paragraph(
                f"{c['section_title']} (p. {c['page_start']}–{c['page_end']}): {c['excerpt'][:140]}...",
                style="List Bullet",
            )

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_pdf_export(payload: dict[str, Any]) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()

    def _esc(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story = [
        Paragraph(_esc(f"{payload['document_title']} — Summary Report"), styles["Title"]),
        Spacer(1, 8),
        Paragraph(
            _esc(
                f"Mode: {payload['mode']} | Language: {payload['output_language']} | Model: {payload['model_name']}"
            ),
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph("Overall Summary", styles["Heading2"]),
        Paragraph(_esc(payload["overall_summary"]), styles["Normal"]),
        Spacer(1, 10),
    ]

    if payload.get("main_takeaways"):
        story.append(Paragraph("Main Takeaways", styles["Heading2"]))
        for item in payload["main_takeaways"]:
            story.append(Paragraph(_esc(f"• {item}"), styles["Normal"]))
        story.append(Spacer(1, 10))

    if payload.get("section_summaries"):
        story.append(Paragraph("Section-by-Section Summary", styles["Heading2"]))
        for sec in payload["section_summaries"]:
            story.append(
                Paragraph(
                    _esc(f"{sec['section_title']} (p. {sec['page_start']}-{sec['page_end']})"),
                    styles["Heading3"],
                )
            )
            story.append(Paragraph(_esc(sec["summary_text"]), styles["Normal"]))
            story.append(Spacer(1, 6))

    doc.build(story)
    return buf.getvalue()


def export_summary(payload: dict[str, Any], fmt: str) -> tuple[bytes, str, str]:
    """Return (file_bytes, media_type, file_extension) for pdf, docx, txt, or md."""
    f = fmt.lower().strip()
    if f == "pdf":
        return build_pdf_export(payload), "application/pdf", "pdf"
    if f == "docx":
        return (
            build_docx_export(payload),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "docx",
        )
    if f == "txt":
        return build_txt_export(payload), "text/plain; charset=utf-8", "txt"
    if f in {"md", "markdown"}:
        return build_markdown_export(payload), "text/markdown; charset=utf-8", "md"
    raise ValueError(f"Unsupported export format: {fmt}")
