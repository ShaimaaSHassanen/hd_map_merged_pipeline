"""Multi-frame raster aggregation — fuse per-sample dense predictions into a globally
coherent map.

The single-pass inference path emits per-sample ``MapElement``s into ``queue.jsonl`` /
the OSM export. Adjacent vehicle frames produce overlapping per-sample predictions of
the same real-world element; concatenating them yields visible fragmentation in the
output (two centerlines for the same lane, parallel by 10cm).

This package fuses those overlapping predictions in a shared UTM raster:

1. :class:`TileGrid` — divides the union of sample BEV footprints into a regular UTM
   tile grid (default 100 m × 100 m + 10 m halo).
2. :class:`RasterAccumulator` — splats per-sample dense masks into per-class per-tile
   rasters, using ``max``-aggregation across overlapping samples.
3. :func:`extract_polylines_from_tile` — skeletonizes the accumulated mask, walks each
   connected component into a polyline, splits at branch points so junction topology
   survives.
4. :func:`stitch_across_tile_boundaries` — matches polyline endpoints across adjacent
   tiles' halo regions; merges the matched pairs so a lane crossing a tile boundary
   becomes one polyline rather than two.

The output is a fresh ``list[MapElement]`` tagged ``SourceInfo.head=\"aggregated_<class>\"``
so it stays distinguishable from the per-sample predictions in the queue / OSM.

This is the production-baseline approach for offline HD-map construction (CSMapping,
THMA, HERE/TomTom proprietary stacks). The classical raster + skeletonize primitive is
also what MapTracker (ECCV 2024 Oral) uses as its raster-latent memory bank — see
``docs/papers/`` for survey context.
"""
from __future__ import annotations

from aggregation.accumulator import RasterAccumulator
from aggregation.cleanup import (
    filter_by_curvature,
    filter_by_length,
    filter_polygons_by_shape,
    merge_overlapping_polylines,
    smooth_polylines,
)
from aggregation.extractor import extract_polylines_from_tile
from aggregation.stitcher import stitch_across_tile_boundaries
from aggregation.tile_grid import TileGrid, TileIndex

__all__ = [
    "RasterAccumulator",
    "TileGrid",
    "TileIndex",
    "extract_polylines_from_tile",
    "filter_by_curvature",
    "filter_by_length",
    "filter_polygons_by_shape",
    "merge_overlapping_polylines",
    "smooth_polylines",
    "stitch_across_tile_boundaries",
]
