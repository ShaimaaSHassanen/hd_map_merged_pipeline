"""Aggregation-cleanup post-processing — five geometric-prior filters.

Covers :mod:`aggregation.cleanup`:

- :func:`merge_overlapping_polylines` — one-sided coverage dedup, with the asymmetric
  duplicate case (short straight + longer curved) that motivated the switch from
  symmetric Chamfer to one-sided coverage.
- :func:`filter_by_length` — per-kind threshold lookup.
- :func:`filter_by_curvature` — 90 degree turn-angle drop.
- :func:`filter_polygons_by_shape` — degenerate convex-hull-ratio drop.
- :func:`smooth_polylines` — endpoints preserved, interior smoothed.
"""
from __future__ import annotations

import numpy as np

from aggregation.cleanup import (
    filter_by_curvature,
    filter_by_length,
    filter_polygons_by_shape,
    merge_overlapping_polylines,
    smooth_polylines,
)
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D


def _polyline(pts: np.ndarray, *, kind: str = "lane", confidence: float = 0.8) -> MapElement:
    return MapElement(
        element_type=ElementType.LANE,
        geometry=Polyline3D(points=pts.astype(np.float64)),
        attributes={"kind": kind, "aggregated": True},
        confidence=confidence,
        source=SourceInfo(branch="", head=f"aggregated_{kind}", sample_id=""),
    )


def _polygon(pts: np.ndarray, *, kind: str = "pedestrian_crossing", confidence: float = 0.8) -> MapElement:
    return MapElement(
        element_type=ElementType.MARKING_POLYGON,
        geometry=Polygon3D(points=pts.astype(np.float64)),
        attributes={"kind": kind, "aggregated": True},
        confidence=confidence,
        source=SourceInfo(branch="", head=f"aggregated_{kind}", sample_id=""),
    )


def test_merge_overlapping_polylines_drops_asymmetric_duplicate():
    """The motivating case: a short straight polyline and a longer curved polyline of
    the same lane. Symmetric Chamfer fails because the curve outliers dominate the
    average; one-sided coverage succeeds because the short side has ~100% of its
    points within ``near_distance_m`` of the long side.

    Pre-fix the pair survived as two separate "lanes" — visible in the user-reported
    dual-lane artefact. Post-fix only the higher-confidence (longer) one survives.
    """
    short = _polyline(
        np.column_stack([np.linspace(0.0, 10.0, 11), np.zeros(11), np.zeros(11)]),
        confidence=0.6,
    )
    # Long polyline: same straight section (0..10) + a curved tail (10..20 with y growing).
    long_xy = np.concatenate([
        np.column_stack([np.linspace(0.0, 10.0, 11), np.zeros(11)]),
        np.column_stack([np.linspace(11.0, 20.0, 10), np.linspace(1.0, 8.0, 10)]),
    ])
    long_pts = np.column_stack([long_xy, np.zeros(long_xy.shape[0])])
    long = _polyline(long_pts, confidence=0.7)
    out = merge_overlapping_polylines([short, long], near_distance_m=0.5, min_overlap_fraction=0.7)
    assert len(out) == 1, f"asymmetric duplicate must collapse to one polyline, got {len(out)}"
    survivor = out[0]
    assert survivor.confidence == 0.7, "higher-confidence polyline must win"
    assert survivor.geometry.points.shape[0] == long_pts.shape[0], "longer polyline must be the survivor"


def test_merge_overlapping_polylines_does_not_merge_different_kinds():
    """Two near-overlapping polylines of different ``kind`` (e.g. a lane centerline next
    to a solid marking line) must stay separate — they're semantically distinct
    elements that happen to be co-located."""
    pts = np.column_stack([np.linspace(0.0, 10.0, 11), np.zeros(11), np.zeros(11)])
    a = _polyline(pts, kind="lane")
    b = _polyline(pts, kind="solid")
    out = merge_overlapping_polylines([a, b], near_distance_m=0.5, min_overlap_fraction=0.7)
    assert len(out) == 2, "different-kind polylines must not merge even when geometrically identical"


def test_merge_overlapping_polylines_respects_near_distance_boundary():
    """Two parallel lane polylines 1.0 m apart must not merge under ``near_distance_m=0.5``
    — the threshold is below the actual lane separation, so coverage is 0%.

    This pins the parameter as a hard boundary rather than a fuzzy hint.
    """
    a_pts = np.column_stack([np.linspace(0.0, 10.0, 11), np.zeros(11), np.zeros(11)])
    b_pts = np.column_stack([np.linspace(0.0, 10.0, 11), np.full(11, 1.0), np.zeros(11)])
    a = _polyline(a_pts)
    b = _polyline(b_pts)
    out = merge_overlapping_polylines([a, b], near_distance_m=0.5, min_overlap_fraction=0.7)
    assert len(out) == 2, "parallel polylines 1m apart must NOT merge under near_distance_m=0.5"


def test_filter_by_length_drops_below_per_kind_threshold():
    """A 1 m lane polyline is below the default 3 m threshold and is dropped; a 5 m
    one survives. Polygons pass through untouched.
    """
    short_lane = _polyline(np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]), kind="lane")
    long_lane = _polyline(np.array([[0.0, 0.0, 0.0], [5.0, 0.0, 0.0]]), kind="lane")
    poly = _polygon(np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 2.0, 0.0]]))
    out_ids = {el.element_id for el in filter_by_length([short_lane, long_lane, poly])}
    assert long_lane.element_id in out_ids and poly.element_id in out_ids
    assert short_lane.element_id not in out_ids, "1m lane segment must be dropped under 3m default threshold"


def test_filter_by_length_per_kind_threshold_lookup():
    """A 0.6 m ``solid`` line passes the 0.5 m solid threshold but a 0.6 m ``lane``
    fails the 3.0 m lane threshold — pinning that the per-kind dict drives per-element
    behaviour, not a single global cutoff.
    """
    solid_short = _polyline(np.array([[0.0, 0.0, 0.0], [0.6, 0.0, 0.0]]), kind="solid")
    lane_short = _polyline(np.array([[0.0, 0.0, 0.0], [0.6, 0.0, 0.0]]), kind="lane")
    out = filter_by_length([solid_short, lane_short])
    kinds = [el.attributes["kind"] for el in out]
    assert "solid" in kinds and "lane" not in kinds


def test_filter_by_curvature_drops_90_degree_turn():
    """A polyline that turns 90 degrees between two segments is dropped; a near-straight
    one survives. Real lanes / curbs at the BEV resolution don't bend that hard.
    """
    sharp = _polyline(np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [10.0, 10.0, 0.0]]))
    straight = _polyline(np.array([[0.0, 0.0, 0.0], [5.0, 0.1, 0.0], [10.0, 0.0, 0.0]]))
    out_ids = {el.element_id for el in filter_by_curvature([sharp, straight], max_segment_angle_deg=89.0)}
    assert straight.element_id in out_ids and sharp.element_id not in out_ids


def test_filter_by_curvature_passes_short_polylines_unchanged():
    """A 2-vertex polyline has no inter-segment angle to evaluate — passes through.
    Pin: the < 3 vertex guard does not silently drop short legitimate segments.
    """
    short = _polyline(np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]]))
    out = filter_by_curvature([short])
    assert out == [short]


def test_filter_polygons_by_shape_drops_outside_area_range():
    """Polygons with area below the per-kind min are dropped; polygons inside the range
    survive. Polylines pass through untouched.
    """
    # pedestrian_crossing range = (3.0, 80.0) m^2.
    tiny = _polygon(np.array([[0.0, 0.0, 0.0], [0.5, 0.0, 0.0], [0.5, 0.5, 0.0], [0.0, 0.5, 0.0]]))
    sane = _polygon(np.array([[0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [4.0, 2.0, 0.0], [0.0, 2.0, 0.0]]))
    line = _polyline(np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]]))
    out_ids = {el.element_id for el in filter_polygons_by_shape([tiny, sane, line])}
    assert sane.element_id in out_ids and line.element_id in out_ids
    assert tiny.element_id not in out_ids, "0.25 m^2 polygon must be dropped (below pedestrian_crossing min of 3.0)"


def test_filter_polygons_by_shape_drops_degenerate_self_intersecting():
    """A non-convex C / U shape has a convex-hull area noticeably larger than its
    shoelace area, exceeding ``max_convex_hull_ratio=1.5``. Pin: it gets dropped on
    the hull-ratio test even when its area sits inside the per-kind range.

    Use ``kind="custom"`` (no entry in the default ``area_range_per_kind`` dict) so
    only the hull-ratio path is exercised — the area check short-circuits to "no
    range supplied, skip".
    """
    # C-shape: a 10x10 square with a 6x8 rectangular bite taken out of the right side.
    # Shoelace area ≈ 100 - 48 = 52; convex hull is the full 10x10 = 100 → ratio ≈ 1.92.
    c_shape = _polygon(
        np.array([
            [0.0, 0.0, 0.0],
            [10.0, 0.0, 0.0],
            [10.0, 1.0, 0.0],
            [4.0, 1.0, 0.0],
            [4.0, 9.0, 0.0],
            [10.0, 9.0, 0.0],
            [10.0, 10.0, 0.0],
            [0.0, 10.0, 0.0],
        ]),
        kind="custom",
    )
    out = filter_polygons_by_shape([c_shape], max_convex_hull_ratio=1.5)
    assert out == [], "C-shape with hull/area ratio > 1.5 must be dropped"


def test_smooth_polylines_preserves_endpoints():
    """The moving-average smoothing must not move the first / last vertex — cross-tile
    stitching done before this pass relies on endpoint positions.
    """
    pts = np.column_stack([
        np.linspace(0.0, 10.0, 11),
        np.array([0.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, 0.0]),  # zigzag
        np.zeros(11),
    ])
    el = _polyline(pts)
    out = smooth_polylines([el], smoothing_factor=0.5)
    assert len(out) == 1
    smoothed = out[0].geometry.points
    assert smoothed.shape == pts.shape, "smoothing must not change vertex count"
    np.testing.assert_allclose(smoothed[0, :2], pts[0, :2], err_msg="first vertex must be preserved")
    np.testing.assert_allclose(smoothed[-1, :2], pts[-1, :2], err_msg="last vertex must be preserved")
    interior_moved = np.linalg.norm(smoothed[1:-1, :2] - pts[1:-1, :2], axis=1).max()
    assert interior_moved > 0.1, "interior zigzag should be smoothed (vertices moved)"
    assert out[0].attributes.get("smoothed") is True


def test_smooth_polylines_passes_short_polylines_unchanged():
    """A 3-vertex polyline is below ``min_vertices_for_smoothing=4`` and returns
    unchanged (no ``smoothed`` attribute added).
    """
    short = _polyline(np.array([[0.0, 0.0, 0.0], [1.0, 0.5, 0.0], [2.0, 0.0, 0.0]]))
    out = smooth_polylines([short], min_vertices_for_smoothing=4)
    assert out == [short]
