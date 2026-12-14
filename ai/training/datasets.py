"""Dataset cleaning, license filtering, deduplication, splitting, and leakage verification."""

from __future__ import annotations

import hashlib
import html
import json
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CTRL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WS_RE = re.compile(r"\s+")
_PUNCT_SPACE_RE = re.compile(r"\s+([.,!?;:])")

NON_COMMERCIAL_TOKENS = ("nc", "non-commercial", "noncommercial")


@dataclass(slots=True)
class DatasetRecord:
    record_id: str
    language: str
    domain: str
    source_text: str
    reference_summary: str
    license: str
    commercial_safe: bool = True

    def content_hash(self) -> str:
        normalized = f"{self.source_text.strip().lower()}||{self.reference_summary.strip().lower()}"
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def is_license_commercial_safe(license_str: str) -> bool:
    lower = license_str.lower()
    return not any(tok in lower for tok in NON_COMMERCIAL_TOKENS)


def clean_text(text: str) -> str:
    """Strip HTML tags/entities, control characters, and normalize whitespace."""
    unescaped = html.unescape(text)
    no_tags = _HTML_TAG_RE.sub(" ", unescaped)
    no_ctrl = _CTRL_CHAR_RE.sub("", no_tags)
    collapsed = _WS_RE.sub(" ", no_ctrl).strip()
    return _PUNCT_SPACE_RE.sub(r"\1", collapsed)


def filter_and_deduplicate(
    records: list[DatasetRecord],
    min_source_words: int = 20,
    min_summary_words: int = 5,
    allow_non_commercial: bool = False,
) -> list[DatasetRecord]:
    """Clean records, enforce license rules, filter short/invalid rows, and deduplicate."""
    seen_hashes: set[str] = set()
    cleaned_records: list[DatasetRecord] = []

    for rec in records:
        safe = rec.commercial_safe and is_license_commercial_safe(rec.license)
        if not allow_non_commercial and not safe:
            continue

        src = clean_text(rec.source_text)
        ref = clean_text(rec.reference_summary)
        if len(src.split()) < min_source_words or len(ref.split()) < min_summary_words:
            continue
        if len(ref.split()) >= len(src.split()):
            continue

        clean_rec = DatasetRecord(
            record_id=rec.record_id,
            language=rec.language.lower().strip(),
            domain=rec.domain.lower().strip(),
            source_text=src,
            reference_summary=ref,
            license=rec.license.strip(),
            commercial_safe=safe,
        )
        digest = clean_rec.content_hash()
        if digest in seen_hashes:
            continue
        seen_hashes.add(digest)
        cleaned_records.append(clean_rec)

    return cleaned_records


def split_dataset(
    records: list[DatasetRecord],
    train_ratio: float = 0.8,
    val_ratio: float = 0.1,
    seed: int = 42,
) -> tuple[list[DatasetRecord], list[DatasetRecord], list[DatasetRecord]]:
    """Deterministically split records into train, validation, and test sets."""
    if not (0.0 < train_ratio < 1.0 and 0.0 <= val_ratio < 1.0 and train_ratio + val_ratio < 1.0):
        raise ValueError("Invalid split ratios")

    shuffled = list(records)
    rng = random.Random(seed)
    rng.shuffle(shuffled)

    n = len(shuffled)
    n_train = max(1, int(n * train_ratio)) if n >= 3 else n
    n_val = max(1, int(n * val_ratio)) if n >= 3 and (n - n_train) >= 2 else 0

    train = shuffled[:n_train]
    val = shuffled[n_train : n_train + n_val]
    test = shuffled[n_train + n_val :]
    return train, val, test


def verify_no_leakage(
    train: list[DatasetRecord],
    val: list[DatasetRecord],
    test: list[DatasetRecord],
) -> None:
    """Raise ValueError if any content hash overlaps between splits."""
    h_train = {r.content_hash() for r in train}
    h_val = {r.content_hash() for r in val}
    h_test = {r.content_hash() for r in test}

    if h_train & h_val:
        raise ValueError("Data leakage detected between train and validation splits")
    if h_train & h_test:
        raise ValueError("Data leakage detected between train and test splits")
    if h_val & h_test:
        raise ValueError("Data leakage detected between validation and test splits")


def write_jsonl(path: Path, records: list[DatasetRecord]) -> str:
    """Write records to JSONL and return file SHA-256 checksum."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(asdict(r), ensure_ascii=False) for r in records]
    payload = "\n".join(lines) + ("\n" if lines else "")
    path.write_text(payload, encoding="utf-8")
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def read_jsonl(path: Path) -> list[DatasetRecord]:
    """Read DatasetRecord items from a JSONL file."""
    records: list[DatasetRecord] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        data: dict[str, Any] = json.loads(raw)
        records.append(DatasetRecord(**data))
    return records
