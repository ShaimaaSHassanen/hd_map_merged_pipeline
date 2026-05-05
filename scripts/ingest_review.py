#!/usr/bin/env python
"""Re-ingest reviewer-corrected JSONL → patch current export + push to training DB."""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from pathlib import Path

from review.feedback import ingest_reviewed
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed", type=Path, required=True, help="Path to reviewed.jsonl")
    parser.add_argument("--export-dir", type=Path, help="Where to apply patches (e.g. outputs/run_001/export)")
    parser.add_argument("--training-db", type=Path, help="Path to training DB JSONL (e.g. outputs/run_001/training_db/labels.jsonl)")
    args = parser.parse_args()

    setup_logging()
    counts = ingest_reviewed(
        reviewed_path=args.reviewed,
        export_dir=args.export_dir,
        training_db_path=args.training_db,
    )
    print(f"patched={counts['patched']}  training_db_rows={counts['training_db_rows']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
