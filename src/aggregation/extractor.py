"""Per-tile polyline + polygon extraction from an accumulated raster.

For each tile that received any sample, run per-class skeletonisation (lane / curb /
marking-line kinds → polylines) or contour finding (polygon-marking kinds → polygons),
and emit ``MapElement``s in UTM coords. Branch points in the skeleton are detected and
the skeleton is split there so junction topology survives.

The output ``MapElement``s are tagged ``SourceInfo.head=\"aggregated_<class>\"`` so they
stay distinguishable from the per-sample predictions in queue.jsonl / OSM. ``sample_id``
is empty (the elements are global, not bound to any single sample).
"""
from __future__ import annotations

import cv2
import numpy as np

from aggregation.tile_grid import TileGrid, TileIndex
from core.class_taxonomy import CLASS_TO_KIND, make_seg_map_element
from core.element import MapElement
from heads._seg_postprocess import contour_to_polygons, skeletonize_to_polylines


def extract_polylines_from_tile(
    grid: TileGrid,
    tile_idx: TileIndex,
    tile_raster: np.ndarray,
    classes: list[str],
    *,
    confidence_threshold: float = 0.5,
    min_polyline_length_px: int = 5,
    min_polygon_area_px: int = 20,
    simplify_tolerance_px: float = 1.0,
    morph_close_kernel_px: int = 5,
) -> list[MapElement]:
    """Extract every per-class polyline / polygon from ``tile_raster`` in the tile.

    ``tile_raster`` is ``(num_classes, processing_size_px, processing_size_px)``,
    matching ``classes`` order. Returns a list of ``MapElement``s in UTM coords with
    ``SourceInfo.head="aggregated_<class>"``.

    Polyline path goes through :func:`heads._seg_postprocess.skeletonize_to_polylines`
    with ``split_branches=True``: skeleton pixels with > 2 neighbours are removed
    BEFORE connected-components labelling, so a Y-junction in the skeleton becomes
    three separate polyline segments. Douglas-Peucker simplification at
    ``simplify_tolerance_px`` keeps the vertex count manageable (typical: 5-20
    vertices per polyline instead of one per skeleton pixel).

    ``morph_close_kernel_px`` runs a morphological closing (dilation → erosion) on the
    binary mask BEFORE skeletonization. This bridges sub-kernel-size gaps caused by
    per-frame prediction noise — two parallel detections 5 px apart (~25 cm at
    5 cm / px) get merged into a single connected component, which skeletonizes to
    one polyline instead of two ghost-parallel duplicates. Set to ``0`` to disable.
    Default 5 px (= 25 cm) is safe vs the closest expected distinct lanes (~3.5 m
    apart = 70 px).
    """
    elements: list[MapElement] = []
    for cls_idx, cls in enumerate(classes):
        kind = CLASS_TO_KIND.get(cls)
        if kind is None:
            continue
        mask = tile_raster[cls_idx] > confidence_threshold
        if not mask.any():
            continue
        mask_u8 = mask.astype(np.uint8)
        if morph_close_kernel_px > 0:
            kernel = cv2.getStructuringElement(
                cv2.MORPH_ELLIPSE, (morph_close_kernel_px, morph_close_kernel_px),
            )
            mask_u8 = cv2.morphologyEx(mask_u8, cv2.MORPH_CLOSE, kernel)
        if kind == "polyline":
            poly_pixels = skeletonize_to_polylines(
                mask_u8,
                min_length_px=min_polyline_length_px,
                simplify_tolerance_px=simplify_tolerance_px,
                split_branches=True,
            )
        else:  # polygon
            poly_pixels = contour_to_polygons(
                mask_u8,
                min_area_px=min_polygon_area_px,
                simplify_tolerance_px=simplify_tolerance_px,
            )
        for pixel_polyline in poly_pixels:
            utm_xyz = _pixel_to_utm_xyz(grid, tile_idx, pixel_polyline)
            min_pts = 2 if kind == "polyline" else 3
            if utm_xyz.shape[0] < min_pts:
                continue
            confidence = float(tile_raster[cls_idx][_pixel_indices(pixel_polyline)].mean())
            elements.append(make_seg_map_element(
                cls, utm_xyz, confidence,
                source_head=f"aggregated_{cls}",
                extra_attrs={"aggregated": True},
            ))
    return elements


def _pixel_to_utm_xyz(grid: TileGrid, tile_idx: TileIndex, pixel_xy: np.ndarray) -> np.ndarray:
    """Tile-pixel ``(N, 2)`` → UTM ``(N, 3)`` xyz with z=0 (BEV is 2.5D, ground-level)."""
    utm_xy = grid.tile_pixel_to_utm(tile_idx, pixel_xy)
    return np.column_stack([utm_xy, np.zeros(utm_xy.shape[0])])


def _pixel_indices(pixel_xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convert ``(N, 2)`` ``(col, row)`` pixel coords to ``(rows, cols)`` index tuples
    suitable for fancy-indexing a ``(H, W)`` array. Used to compute the per-element
    confidence as the mean of contributing raster cells.
    """
    cols = np.clip(pixel_xy[:, 0].astype(int), 0, None)
    rows = np.clip(pixel_xy[:, 1].astype(int), 0, None)
    return rows, cols


__all__ = ["extract_polylines_from_tile"]
