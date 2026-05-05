"""Append-only training database — labeled samples reused for per-head fine-tunes.

JSONL format. Each row carries enough context to reconstruct a training sample for the head it
came from: the element itself, the source sample key (``run_name/sample_id``), the head it
should retrain, and the reviewer's edits.

Real implementation can swap to Parquet for fast columnar reads at scale; the JSONL choice keeps
the foundation light and append-friendly.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

from core.element import MapElement
from review.queue import _element_to_jsonable, _jsonable_to_element


class TrainingDB:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, element: MapElement, *, head: str, reviewer: str | None = None) -> None:
        row = {
            "head": head,
            "reviewer": reviewer,
            "element": _element_to_jsonable(element),
        }
        with self.path.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(row, ensure_ascii=False) + "\n")

    def rows_for_head(self, head: str) -> Iterator[dict[str, Any]]:
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("head") == head:
                    yield {
                        "head": row["head"],
                        "reviewer": row.get("reviewer"),
                        "element": _jsonable_to_element(row["element"]),
                    }

    def __len__(self) -> int:
        if not self.path.exists():
            return 0
        with self.path.open("r", encoding="utf-8") as fp:
            return sum(1 for line in fp if line.strip())


__all__ = ["TrainingDB"]
