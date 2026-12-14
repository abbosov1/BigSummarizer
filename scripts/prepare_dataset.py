#!/usr/bin/env python3
"""Prepare, clean, license-check, deduplicate, and split a summarization dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ai.training.datasets import (
    filter_and_deduplicate,
    read_jsonl,
    split_dataset,
    verify_no_leakage,
    write_jsonl,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean and split JSONL summarization dataset.")
    parser.add_argument("--input", type=Path, required=True, help="Input JSONL file")
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    raw_records = read_jsonl(args.input)
    clean_records = filter_and_deduplicate(raw_records, allow_non_commercial=False)
    train, val, test = split_dataset(clean_records, seed=args.seed)
    verify_no_leakage(train, val, test)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": str(args.input),
        "raw_count": len(raw_records),
        "clean_count": len(clean_records),
        "splits": {
            "train": {"count": len(train), "sha256": write_jsonl(args.output_dir / "train.jsonl", train)},
            "val": {"count": len(val), "sha256": write_jsonl(args.output_dir / "val.jsonl", val)},
            "test": {"count": len(test), "sha256": write_jsonl(args.output_dir / "test.jsonl", test)},
        },
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
