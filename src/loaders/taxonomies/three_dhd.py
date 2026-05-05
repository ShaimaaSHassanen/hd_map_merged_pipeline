"""3DHD CityScenes taxonomy.

Maps 3DHD's on-disk ``cls`` values to our canonical ``kind`` keys. Where 3DHD stores a
conceptually line-shaped element as a polygon (``stop_line``), we promote it to a centerline
polyline at parse time so the line detector can share features.
"""
from __future__ import annotations

from loaders.taxonomies import HDMapTaxonomy

THREE_DHD_TAXONOMY = HDMapTaxonomy(
    kind_map={
        "solid_line": "solid",
        "dashed_line": "dashed",
        "zebra_marking": "pedestrian_crossing",
        "shaded_area_marking": "chevron",
        # Pass-through (listed here for documentation):
        # "stop_line" → "stop_line"
        # "arrow_left" → "arrow_left"  (and the 7 other arrow variants)
        # "high_curb"/"low_curb" → high_curb/low_curb (curbs head doesn't currently sub-classify)
        # "negation" → "negation"
        # "symbol" → "symbol", "text" → "text"
        # "bicycle_crossing" → "bicycle_crossing", "pedestrian_crossing" → "pedestrian_crossing"
    },
    polygon_to_line_kinds=frozenset({"stop_line"}),
)


__all__ = ["THREE_DHD_TAXONOMY"]
