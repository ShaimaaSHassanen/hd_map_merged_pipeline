"""``core.geometry.unique_vertex_count`` — round-and-dedup vertex count helper.

Shared by :func:`heads._seg_postprocess.contour_to_polygons` (pixel-tol gate) and
:func:`training.metrics._polygon_iou` (µm-tol gate). Two sites, one helper — pin the
behaviour at the helper level so both call sites stay consistent and the regression
("shapely raises on degenerate polygons mid-validation") can't come back via either path.
"""
from __future__ import annotations

import numpy as np

from core.geometry import unique_vertex_count


def test_unique_vertex_count_distinct_vertices_returned_as_is():
    xy = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], dtype=np.float64)
    assert unique_vertex_count(xy, tol=1.0) == 4


def test_unique_vertex_count_empty_input_returns_zero():
    """Pin: zero-row input does not crash and returns 0 (callers gate on ``>= 3``)."""
    xy = np.zeros((0, 2), dtype=np.float64)
    assert unique_vertex_count(xy, tol=1.0) == 0


def test_unique_vertex_count_collinear_pixels_collapse_under_pixel_tol():
    """Two near-identical pixel coords (sub-pixel apart) collapse to 1 unique vertex
    when ``tol=1.0`` (the pixel-snap used by ``contour_to_polygons``).

    This is the post-simplification shape that triggered the original bug — a thin
    strip whose ``approxPolyDP`` output collapsed to two near-identical points,
    breaking ``shapely.geometry.Polygon`` downstream.
    """
    # All three points are within ±0.4 of (5, 5), so np.round snaps each to (5, 5).
    # (np.round uses banker's rounding — 5.5 → 6 — so keep deltas strictly under 0.5.)
    xy = np.array([[5.0, 5.0], [5.4, 5.4], [4.6, 4.8]], dtype=np.float64)
    assert unique_vertex_count(xy, tol=1.0) == 1


def test_unique_vertex_count_pixel_tol_keeps_pixels_more_than_one_apart_distinct():
    xy = np.array([[5.0, 5.0], [7.0, 5.0], [5.0, 8.0]], dtype=np.float64)
    assert unique_vertex_count(xy, tol=1.0) == 3


def test_unique_vertex_count_micron_tol_for_utm_metres_collapses_near_duplicates():
    """UTM-metre callers (the IoU metric) pass ``tol=1e-6`` (1 µm). Two vertices
    1e-9 m apart collapse to 1; vertices 1e-3 m apart stay distinct.
    """
    near_dup = np.array([[564000.0, 5934000.0], [564000.000000001, 5934000.0]], dtype=np.float64)
    assert unique_vertex_count(near_dup, tol=1e-6) == 1

    distinct = np.array(
        [[564000.0, 5934000.0], [564000.001, 5934000.0], [564000.0, 5934000.001]],
        dtype=np.float64,
    )
    assert unique_vertex_count(distinct, tol=1e-6) == 3


def test_unique_vertex_count_degenerate_strip_under_pixel_tol_below_three():
    """Concrete degenerate-polygon shape: a 4-vertex axis-aligned thin strip whose
    simplification flattens it to ~2 unique snapped pixels. This is the shape
    ``contour_to_polygons`` needs to filter — pin that the helper reports < 3.
    """
    xy = np.array([[5.0, 30.0], [55.0, 30.0], [55.0, 30.4], [5.0, 30.4]], dtype=np.float64)
    assert unique_vertex_count(xy, tol=1.0) < 3


def test_unique_vertex_count_triangle_keeps_three_unique():
    """Sanity: a non-degenerate triangle has 3 unique vertices under any reasonable tol."""
    xy = np.array([[0.0, 0.0], [10.0, 0.0], [5.0, 8.0]], dtype=np.float64)
    assert unique_vertex_count(xy, tol=1.0) == 3
    assert unique_vertex_count(xy, tol=1e-6) == 3


__all__: list[str] = []
