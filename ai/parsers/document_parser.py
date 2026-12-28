"""Multi-format document parsing with structure extraction and SSRF-safe URL import."""

from __future__ import annotations

import ipaddress
import re
import socket
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pymupdf
from bs4 import BeautifulSoup
from docx import Document as DocxDocument

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
_NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*\.?)\s+([A-ZА-ЯЁO'G'][A-Za-zА-Яа-яЁё0-9\s\-:,/'()]{2,90})$")


class SSRFError(ValueError):
    """Raised when a URL fails SSRF safety checks."""


@dataclass(slots=True)
class ParsedPage:
    page_number: int
    text: str


@dataclass(slots=True)
class ParsedSection:
    title: str
    level: int
    page_start: int
    page_end: int
    text: str


@dataclass(slots=True)
class ParsedDocument:
    title: str
    file_type: str
    pages: list[ParsedPage]
    sections: list[ParsedSection] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.text for p in self.pages if p.text.strip())

    @property
    def page_count(self) -> int:
        return len(self.pages)

    @property
    def word_count(self) -> int:
        return len(self.full_text.split())


def detect_sections(pages: list[ParsedPage], default_title: str = "Overview") -> list[ParsedSection]:
    """Detect logical headings and sections while preserving exact page boundaries."""
    sections: list[ParsedSection] = []
    cur_title = default_title
    cur_level = 1
    cur_start = pages[0].page_number if pages else 1
    cur_end = cur_start
    cur_lines: list[str] = []

    def _flush() -> None:
        text = "\n".join(cur_lines).strip()
        if text:
            sections.append(
                ParsedSection(
                    title=cur_title,
                    level=cur_level,
                    page_start=cur_start,
                    page_end=cur_end,
                    text=text,
                )
            )

    for page in pages:
        for raw_line in page.text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            md_match = _MD_HEADING_RE.match(line)
            num_match = _NUMBERED_HEADING_RE.match(line) if not md_match else None

            if md_match:
                _flush()
                cur_level = len(md_match.group(1))
                cur_title = md_match.group(2).strip()
                cur_start = page.page_number
                cur_end = page.page_number
                cur_lines = []
            elif num_match and len(line.split()) <= 12:
                _flush()
                cur_level = 1 if "." not in num_match.group(1).rstrip(".") else 2
                cur_title = line
                cur_start = page.page_number
                cur_end = page.page_number
                cur_lines = []
            else:
                cur_end = page.page_number
                cur_lines.append(line)

    _flush()
    if not sections and pages:
        sections.append(
            ParsedSection(
                title=default_title,
                level=1,
                page_start=pages[0].page_number,
                page_end=pages[-1].page_number,
                text="\n\n".join(p.text for p in pages).strip(),
            )
        )
    return sections


def parse_pdf_bytes(data: bytes, title: str) -> ParsedDocument:
    pages: list[ParsedPage] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for idx, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            pages.append(ParsedPage(page_number=idx, text=text))
    sections = detect_sections(pages, default_title=title)
    return ParsedDocument(title=title, file_type="pdf", pages=pages, sections=sections)


def parse_docx_bytes(data: bytes, title: str) -> ParsedDocument:
    doc = DocxDocument(BytesIO(data))
    lines: list[tuple[str, int]] = []
    from docx.oxml.ns import qn
    from docx.table import Table, _Cell
    from docx.text.paragraph import Paragraph

    for block in doc.element.body:
        if block.tag == qn("w:tbl"):
            table = Table(block, doc)
            for row in table.rows:
                # Use physical Word cells so merged content is not repeated by row.cells.
                cells = [" ".join(_Cell(tc, table).text.split()) for tc in row._tr.tc_lst]
                if any(cells):
                    lines.append(("| " + " | ".join(cells) + " |", sum(len(v.split()) for v in cells)))
            continue
        if block.tag != qn("w:p"):
            continue
        para = Paragraph(block, doc)
        txt = para.text.strip()
        if not txt:
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        if style_name.startswith("heading"):
            level_digits = "".join(ch for ch in style_name if ch.isdigit())
            level = int(level_digits) if level_digits else 1
            txt = f"{'#' * min(level, 6)} {txt}"
        lines.append((txt, len(txt.split())))

    # Split into virtual pages (~450 words each) so long DOCX has meaningful page refs
    pages: list[ParsedPage] = []
    buf: list[str] = []
    words = 0
    page_num = 1
    for line, count in lines:
        buf.append(line)
        words += count
        if words >= 450:
            pages.append(ParsedPage(page_number=page_num, text="\n".join(buf)))
            page_num += 1
            buf = []
            words = 0
    if buf or not pages:
        pages.append(ParsedPage(page_number=page_num, text="\n".join(buf)))

    sections = detect_sections(pages, default_title=title)
    return ParsedDocument(title=title, file_type="docx", pages=pages, sections=sections)


def parse_html_bytes(data: bytes, title: str) -> ParsedDocument:
    soup = BeautifulSoup(data.decode("utf-8", errors="replace"), "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "aside"]):
        tag.decompose()
    doc_title = soup.title.string.strip() if soup.title and soup.title.string else title

    lines: list[str] = []
    for el in soup.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        txt = " ".join(el.get_text(" ", strip=True).split())
        if not txt:
            continue
        if el.name in {"h1", "h2", "h3", "h4"}:
            level = int(el.name[1])
            lines.append(f"{'#' * level} {txt}")
        else:
            lines.append(txt)

    text = "\n".join(lines) if lines else soup.get_text("\n", strip=True)
    pages = [ParsedPage(page_number=1, text=text)]
    sections = detect_sections(pages, default_title=doc_title)
    return ParsedDocument(title=doc_title, file_type="html", pages=pages, sections=sections)


def parse_text_bytes(data: bytes, title: str, file_type: str = "txt") -> ParsedDocument:
    text = data.decode("utf-8", errors="replace").strip()
    pages = [ParsedPage(page_number=1, text=text)]
    sections = detect_sections(pages, default_title=title)
    return ParsedDocument(title=title, file_type=file_type, pages=pages, sections=sections)


def parse_document_bytes(data: bytes, filename: str) -> ParsedDocument:
    ext = Path(filename).suffix.lower().lstrip(".")
    title = Path(filename).stem or "Untitled Document"
    if ext == "pdf":
        return parse_pdf_bytes(data, title)
    if ext == "docx":
        return parse_docx_bytes(data, title)
    if ext in {"html", "htm"}:
        return parse_html_bytes(data, title)
    if ext in {"md", "markdown"}:
        return parse_text_bytes(data, title, file_type="md")
    if ext == "txt":
        return parse_text_bytes(data, title, file_type="txt")
    raise ValueError(f"Unsupported file format: .{ext}")


def parse_document_file(path: Path) -> ParsedDocument:
    return parse_document_bytes(path.read_bytes(), path.name)


def _is_blocked_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_url_ssrf(url: str) -> str:
    """Validate that a URL uses http/https and resolves only to public IP addresses."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise SSRFError("Only http and https URLs are allowed")
    if not parsed.hostname:
        raise SSRFError("URL must contain a valid hostname")

    host = parsed.hostname.lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise SSRFError(f"Blocked internal hostname: {host}")

    # Direct IP literal check
    try:
        if _is_blocked_ip(host):
            raise SSRFError(f"Blocked private/internal IP address: {host}")
        return url.strip()
    except ValueError:
        pass

    # DNS resolution check
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise SSRFError(f"Could not resolve hostname: {host}") from exc

    for _, _, _, _, sockaddr in infos:
        ip_str = sockaddr[0]
        if _is_blocked_ip(ip_str):
            raise SSRFError(f"Hostname {host} resolves to blocked IP {ip_str}")

    return url.strip()


def fetch_url_document(url: str, timeout_seconds: float = 10.0, max_bytes: int = 5_000_000) -> ParsedDocument:
    """Fetch an HTML article safely with SSRF checks on initial URL and redirects."""
    safe_url = validate_url_ssrf(url)
    with httpx.Client(follow_redirects=False, timeout=timeout_seconds) as client:
        current = safe_url
        for _ in range(4):
            resp = client.get(current, headers={"User-Agent": "BigSummarizer/1.0"})
            if resp.is_redirect and resp.headers.get("location"):
                next_url = str(resp.url.join(resp.headers["location"]))
                current = validate_url_ssrf(next_url)
                continue
            resp.raise_for_status()
            content = resp.content[:max_bytes]
            return parse_html_bytes(content, title=urlparse(current).netloc)
    raise SSRFError("Too many redirects")
