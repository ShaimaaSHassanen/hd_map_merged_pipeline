"""``core.geometry.unique_vertex_count`` — round-and-dedup vertex count helper.

Shared by :func:`heads._seg_postprocess.contour_to_polygons` (pixel-tol gate) and
:func:`training.metrics._polygon_iou` (µm-tol gate). Two sites, one helper — pin the
behaviour at the helper level so both call sites stay consistent and the regression
("shapely raises on degenerate polygons mid-validation") can't come back via either path.
"""
from __future__ import annotations

import numpy as np

from core.geometry import (
    arc_length_xy,
    polygon_area_xy,
    polyline_chamfer_xy,
    resample_by_arc_length,
    unique_vertex_count,
)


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


def test_arc_length_xy_sums_segment_lengths_and_ignores_z():
    """Arc length is the sum of consecutive xy segment lengths; z is dropped.

    Three points at (0,0,0) -> (3,0,5) -> (3,4,9) have xy arc length 3 + 4 = 7;
    the large z deltas must not affect the result.
    """
    pts = np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 5.0], [3.0, 4.0, 9.0]])
    assert arc_length_xy(pts) == 7.0


def test_arc_length_xy_returns_zero_for_single_point():
    """Pin: < 2 points -> 0.0 (caller-side `if length < threshold` then short-circuits)."""
    assert arc_length_xy(np.array([[1.0, 2.0]])) == 0.0
    assert arc_length_xy(np.zeros((0, 2))) == 0.0


def test_polygon_area_xy_unit_square():
    """Unit-square area = 1.0; sign is dropped (shoelace returns abs)."""
    pts = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    assert polygon_area_xy(pts) == 1.0
    # Reverse winding (clockwise) must give the same unsigned area.
    assert polygon_area_xy(pts[::-1]) == 1.0


def test_polygon_area_xy_returns_zero_for_under_three_vertices():
    assert polygon_area_xy(np.array([[0.0, 0.0]])) == 0.0
    assert polygon_area_xy(np.array([[0.0, 0.0], [1.0, 0.0]])) == 0.0


def test_polyline_chamfer_xy_zero_for_identical_polylines():
    pts = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]])
    assert polyline_chamfer_xy(pts, pts) == 0.0


def test_polyline_chamfer_xy_grows_with_separation():
    """Two parallel polylines `d` apart have Chamfer = `d` (each min-distance equals d)."""
    a = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]])
    b = a + np.array([0.0, 1.5])
    assert polyline_chamfer_xy(a, b) == 1.5


def test_polyline_chamfer_xy_returns_inf_on_empty():
    """Pin: empty input -> inf so callers' `< threshold` checks fail-safe."""
    assert polyline_chamfer_xy(np.zeros((0, 2)), np.array([[0.0, 0.0]])) == float("inf")


def test_resample_by_arc_length_num_points_uniform_step():
    """A straight 10 m line resampled to N=11 points yields 1.0 m spacing exactly."""
    pts = np.array([[0.0, 0.0], [10.0, 0.0]])
    out = resample_by_arc_length(pts, num_points=11)
    assert out.shape == (11, 2)
    spacings = np.linalg.norm(np.diff(out, axis=0), axis=1)
    np.testing.assert_allclose(spacings, np.full(10, 1.0))


def test_resample_by_arc_length_step_metric():
    """Step-based mode: a 10 m line at step=2.0 gives ceil(10/2)+1 = 6 points spanning the line."""
    pts = np.array([[0.0, 0.0], [10.0, 0.0]])
    out = resample_by_arc_length(pts, step=2.0)
    assert out.shape == (6, 2)
    np.testing.assert_allclose(out[0], pts[0])
    np.testing.assert_allclose(out[-1], pts[-1])


def test_resample_by_arc_length_preserves_dimensionality_with_z():
    """3D input -> 3D output (z is interpolated, not dropped)."""
    pts = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 5.0]])
    out = resample_by_arc_length(pts, num_points=3)
    assert out.shape == (3, 3)
    assert out[1, 2] == 2.5


def test_resample_by_arc_length_requires_exactly_one_mode():
    """Pin: cannot specify both num_points and step (or neither)."""
    pts = np.array([[0.0, 0.0], [1.0, 0.0]])
    import pytest
    with pytest.raises(ValueError):
        resample_by_arc_length(pts, num_points=5, step=0.1)
    with pytest.raises(ValueError):
        resample_by_arc_length(pts)


__all__: list[str] = []
