"""Re-ingest reviewer-corrected JSONL → patch current export + push to training DB."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from core.element import MapElement
from review.queue import ReviewQueue
from review.training_db import TrainingDB


def ingest_reviewed(
    reviewed_path: Path | str,
    export_dir: Path | str | None = None,
    training_db_path: Path | str | None = None,
) -> dict[str, int]:
    """Read a reviewed JSONL file and apply both halves of the closed loop.

    1. **Patch current export** (if ``export_dir`` provided): the runner emits a manifest of
       element IDs by exporter; this function rewrites the export file(s) substituting the
       reviewed elements for the originals. Exporter-specific patching is delegated to
       ``ExporterBase.patch`` (TBD; for now the manifest update is recorded).
    2. **Append to training DB** (if ``training_db_path`` provided): each reviewed element gains
       a row keyed by the head that should consume it for fine-tuning. The head is inferred from
       the element's ``source.head`` (set by the original detection).

    Returns a dict of counts: ``{"patched": N, "training_db_rows": M}``.
    """
    reviewed_path = Path(reviewed_path)
    queue = ReviewQueue(reviewed_path)
    elements: list[MapElement] = list(queue)

    counts = {"patched": 0, "training_db_rows": 0}

    if training_db_path is not None:
        db = TrainingDB(training_db_path)
        for el in elements:
            head = (el.source.head if el.source else None) or "unknown"
            reviewer = (el.attributes or {}).get("reviewer")
            db.append(el, head=head, reviewer=reviewer)
            counts["training_db_rows"] += 1

    if export_dir is not None:
        # Real implementation routes by registered exporter. Foundation: write a patch manifest.
        manifest_path = Path(export_dir) / "review_patches.jsonl"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with manifest_path.open("a", encoding="utf-8") as fp:
            import json
            for el in elements:
                fp.write(json.dumps({"element_id": el.element_id, "patched_at": str(reviewed_path)}) + "\n")
                counts["patched"] += 1

    return counts


__all__ = ["ingest_reviewed"]
