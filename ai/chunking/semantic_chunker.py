"""Semantic chunker preserving section boundaries, sentence integrity, and page metadata."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ai.parsers.document_parser import ParsedDocument

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(slots=True)
class DocumentChunk:
    chunk_index: int
    section_title: str
    page_start: int
    page_end: int
    char_start: int
    char_end: int
    text: str
    word_count: int


def chunk_document(
    doc: ParsedDocument,
    max_words: int = 280,
    overlap_words: int = 40,
) -> list[DocumentChunk]:
    """Split a ParsedDocument into overlapping semantic chunks aligned to sections."""
    chunks: list[DocumentChunk] = []
    chunk_idx = 0
    running_char_offset = 0

    for section in doc.sections:
        sentences = [s.strip() for s in _SENTENCE_RE.split(section.text) if s.strip()]
        if not sentences:
            continue

        cur_sents: list[str] = []
        cur_words = 0

        for sent in sentences:
            w_count = len(sent.split())
            if cur_sents and cur_words + w_count > max_words:
                chunk_text = " ".join(cur_sents)
                char_start = running_char_offset
                char_end = char_start + len(chunk_text)
                chunks.append(
                    DocumentChunk(
                        chunk_index=chunk_idx,
                        section_title=section.title,
                        page_start=section.page_start,
                        page_end=section.page_end,
                        char_start=char_start,
                        char_end=char_end,
                        text=chunk_text,
                        word_count=cur_words,
                    )
                )
                chunk_idx += 1
                running_char_offset = char_end + 1

                # Keep trailing overlap sentences
                overlap_buf: list[str] = []
                ov_words = 0
                for prev_sent in reversed(cur_sents):
                    pw = len(prev_sent.split())
                    if ov_words + pw > overlap_words:
                        break
                    overlap_buf.insert(0, prev_sent)
                    ov_words += pw
                cur_sents = overlap_buf
                cur_words = ov_words

            cur_sents.append(sent)
            cur_words += w_count

        if cur_sents:
            chunk_text = " ".join(cur_sents)
            char_start = running_char_offset
            char_end = char_start + len(chunk_text)
            chunks.append(
                DocumentChunk(
                    chunk_index=chunk_idx,
                    section_title=section.title,
                    page_start=section.page_start,
                    page_end=section.page_end,
                    char_start=char_start,
                    char_end=char_end,
                    text=chunk_text,
                    word_count=cur_words,
                )
            )
            chunk_idx += 1
            running_char_offset = char_end + 1

    return chunks
