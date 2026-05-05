"""Per-dataset taxonomy rules — translate on-disk class names to our canonical ``kind`` keys.

Each HD-map dataset has its own naming conventions. The pipeline operates on a single
canonical taxonomy (``solid``, ``dashed``, ``stop_line``, ``pedestrian_crossing``, ``chevron``,
``arrow_*``, …); per-dataset taxonomies translate on ingest so downstream code never sees
dataset-specific names.

To add support for a new dataset:
1. Create ``loaders/taxonomies/<dataset_name>.py`` exporting a ``HDMapTaxonomy`` instance.
2. Pass it to ``HDMap.from_directory(..., taxonomy=<...>)`` in your dataset adapter.

The default taxonomy is identity: pass-through with no polygon-to-line conversions.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class HDMapTaxonomy:
    """Rules for translating one HD-map dataset's class names to our canonical ``kind`` keys.

    Fields:
    - ``kind_map``: ``{on_disk_cls: canonical_kind}``. Anything not listed passes through
      unchanged.
    - ``polygon_to_line_kinds``: canonical kinds whose entries should be converted from polygon
      to centerline polyline at parse time (so the line detector can share features across
      all line-shaped markings even when the source dataset stores them as polygons).
    """

    kind_map: dict[str, str] = field(default_factory=dict)
    polygon_to_line_kinds: frozenset[str] = field(default_factory=frozenset)

    def normalize_kind(self, on_disk_cls: str | None) -> str | None:
        if on_disk_cls is None:
            return None
        return self.kind_map.get(on_disk_cls, on_disk_cls)


DEFAULT_TAXONOMY = HDMapTaxonomy()


__all__ = ["DEFAULT_TAXONOMY", "HDMapTaxonomy"]
