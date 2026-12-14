"""Phase 3 — Dataset engineering, license filtering, and leakage tests."""

from pathlib import Path

import pytest

from ai.training.datasets import (
    DatasetRecord,
    clean_text,
    filter_and_deduplicate,
    is_license_commercial_safe,
    read_jsonl,
    split_dataset,
    verify_no_leakage,
    write_jsonl,
)

ROOT = Path(__file__).resolve().parent.parent


def test_clean_text_strips_html_and_noise():
    raw = "<p>Hello &amp; <b>world</b>!\x00   Extra   spaces.</p>"
    assert clean_text(raw) == "Hello & world! Extra spaces."


def test_license_filtering_blocks_non_commercial():
    assert is_license_commercial_safe("Apache-2.0") is True
    assert is_license_commercial_safe("MIT") is True
    assert is_license_commercial_safe("CC-BY-NC-SA-4.0") is False


def test_filter_dedup_split_and_no_leakage(tmp_path: Path):
    base_text = " ".join(f"word{i}" for i in range(40))
    records = [
        DatasetRecord("1", "en", "tech", base_text + " alpha", "short summary alpha one two", "Apache-2.0"),
        DatasetRecord("1-dup", "en", "tech", base_text + " alpha", "short summary alpha one two", "Apache-2.0"),
        DatasetRecord("2", "uz", "tech", base_text + " beta", "qisqa xulosa beta bir ikki", "MIT"),
        DatasetRecord("3", "ru", "tech", base_text + " gamma", "краткое резюме гамма один два", "Apache-2.0"),
        DatasetRecord("4", "en", "news", base_text + " delta", "short summary delta one two", "CC-BY-NC-SA-4.0"),
        DatasetRecord("5", "en", "news", "too short", "tiny", "Apache-2.0"),
        DatasetRecord("6", "en", "biz", base_text + " epsilon", "short summary epsilon one two", "Apache-2.0"),
        DatasetRecord("7", "uz", "biz", base_text + " zeta", "qisqa xulosa zeta bir ikki", "Apache-2.0"),
    ]

    cleaned = filter_and_deduplicate(records, allow_non_commercial=False)
    ids = {r.record_id for r in cleaned}
    assert "4" not in ids  # CC-BY-NC-SA-4.0 excluded
    assert "5" not in ids  # too short excluded
    assert len(cleaned) == 5  # duplicate removed

    train, val, test = split_dataset(cleaned, train_ratio=0.6, val_ratio=0.2, seed=42)
    verify_no_leakage(train, val, test)
    assert len(train) + len(val) + len(test) == 5

    # Deliberately introduce leakage and confirm detector catches it
    with pytest.raises(ValueError, match="leakage"):
        verify_no_leakage(train, val + [train[0]], test)

    out_path = tmp_path / "train.jsonl"
    checksum = write_jsonl(out_path, train)
    assert len(checksum) == 64
    reloaded = read_jsonl(out_path)
    assert len(reloaded) == len(train)


def test_curated_multilingual_eval_set_integrity():
    eval_path = ROOT / "data" / "evaluation" / "multilingual_eval.jsonl"
    records = read_jsonl(eval_path)
    assert len(records) >= 6
    langs = {r.language for r in records}
    assert {"en", "uz", "ru"}.issubset(langs)
    for rec in records:
        assert rec.commercial_safe is True
        assert is_license_commercial_safe(rec.license) is True
