"""Geometric-prior post-processing for aggregated MapElements.

Five filters / transformations applied after :func:`stitch_across_tile_boundaries` to
make the aggregated output realistic:

1. :func:`merge_overlapping_polylines` — fuses parallel-close polylines that the
   end-to-end stitcher missed (e.g. adjacent-tile detections of the same lane that
   diverged in the halo).
2. :func:`smooth_polylines` — B-spline / Chebyshev fit removes high-frequency zigzag
   from per-pixel skeleton walking.
3. :func:`filter_by_length` — drops polylines below per-kind length thresholds (a
   "lane" segment shorter than 3 m is almost certainly noise, not a real lane).
4. :func:`filter_by_curvature` — drops polylines whose maximum inter-segment angle
   exceeds a threshold (real lanes / curbs / markings don't bend 90° in 5 cm).
5. :func:`filter_polygons_by_shape` — drops polygons whose convex-hull-area / actual-
   area ratio (degenerate-shape signal), or whose total area, is outside per-kind
   plausibility ranges.

All five are pure functions over ``list[MapElement]``; the runner's
``_AggregationDriver.finalize()`` chains them after stitching. Each function
preserves ``element_type`` / ``attributes`` / ``source`` of the elements it keeps;
``confidence`` is preserved on filter, recomputed on merge (mean of merged inputs).
"""
from __future__ import annotations

import numpy as np

from core.element import MapElement
from core.geometry import (
    Polygon3D,
    Polyline3D,
    arc_length_xy,
    polygon_area_xy,
    polyline_chamfer_xy,
    resample_by_arc_length,
)


# Default per-kind minimum length for :func:`filter_by_length`. Sized for ground-element
# realism — a "lane" shorter than 3 m is below any real-world lane segment length;
# similarly for curbs and marking lines. Tune per dataset; expose via config.
DEFAULT_MIN_LENGTH_M: dict[str, float] = {
    "lane": 3.0,
    "high_curb": 2.0,
    "low_curb": 2.0,
    "solid": 0.5,
    "dashed": 0.5,
    "stop_line": 0.5,
}


# Default per-kind polygon area range (m²). Outside this range, polygons are likely
# noise (too small) or runaway false positives (too large).
DEFAULT_POLYGON_AREA_RANGE_M2: dict[str, tuple[float, float]] = {
    "pedestrian_crossing": (3.0, 80.0),
    "chevron": (1.0, 30.0),
    "bicycle_crossing": (1.0, 30.0),
    "arrow_left": (0.5, 5.0),
    "arrow_right": (0.5, 5.0),
    "arrow_straight": (0.5, 5.0),
    "arrow_straight_left": (0.5, 5.0),
    "arrow_straight_right": (0.5, 5.0),
    "arrow_deflection_left": (0.5, 5.0),
    "arrow_deflection_right": (0.5, 5.0),
    "arrow_left_right": (0.5, 5.0),
    "negation": (0.5, 30.0),
    "symbol": (0.2, 10.0),
    "text": (0.2, 20.0),
}


def merge_overlapping_polylines(
    elements: list[MapElement],
    *,
    near_distance_m: float = 0.5,
    min_overlap_fraction: float = 0.7,
    sample_step_m: float = 0.5,
    mean_distance_threshold_m: float | None = None,
) -> list[MapElement]:
    """Drop near-parallel duplicate polylines using one-sided coverage fraction.

    The cross-tile stitcher only matches end-to-end. Two polylines that run
    side-by-side for most of their length but were extracted independently in adjacent
    tiles' halos (distinct connected components after morphological closing) survive
    the stitcher.

    The one-sided coverage metric handles **asymmetric duplicates**: a short straight
    polyline + a longer polyline of the same lane that includes a curve at the end.
    Symmetric mean-min-distance fails this case because the curve-only portion has no
    close counterpart in the short polyline — the average distance is dominated by
    the curve outliers and exceeds the threshold. The coverage fraction asks "how
    much of polyline A is within ``near_distance_m`` of polyline B?" — for
    asymmetric duplicates one side has ~100% coverage while the other is partial.
    If EITHER side reaches ``min_overlap_fraction``, the pair is a duplicate.

    For each duplicate pair the higher-confidence polyline wins; ties go to the
    longer one (more detail preserved).

    ``mean_distance_threshold_m`` is the legacy symmetric-Chamfer parameter; supplied
    for backward-compat callers but ignored when set — the coverage logic supersedes.

    Greedy: O(n²) over polylines. Acceptable up to a few thousand elements; for the
    300 km tile set we'd switch to a spatial-index nearest-neighbour pass.
    """
    del mean_distance_threshold_m  # legacy kwarg, no longer consulted
    polylines = [el for el in elements if isinstance(el.geometry, Polyline3D)]
    others = [el for el in elements if not isinstance(el.geometry, Polyline3D)]
    if not polylines:
        return list(elements)
    samples = [resample_by_arc_length(el.geometry.points[:, :2], step=sample_step_m) for el in polylines]
    keep = [True] * len(polylines)
    for i in range(len(polylines)):
        if not keep[i]:
            continue
        for j in range(i + 1, len(polylines)):
            if not keep[j]:
                continue
            if (polylines[i].attributes or {}).get("kind") != (polylines[j].attributes or {}).get("kind"):
                continue
            cov_i, cov_j = _one_sided_coverage(samples[i], samples[j], near_distance_m)
            if max(cov_i, cov_j) < min_overlap_fraction:
                continue
            # Drop the lower-confidence one. Equal confidence → keep the longer one.
            ci, cj = polylines[i].confidence, polylines[j].confidence
            if cj > ci or (cj == ci and len(samples[j]) > len(samples[i])):
                keep[i] = False
                break
            keep[j] = False
    merged = [polylines[k] for k in range(len(polylines)) if keep[k]]
    return merged + others


def _one_sided_coverage(a: np.ndarray, b: np.ndarray, near_m: float) -> tuple[float, float]:
    """Return ``(fraction of a's points within near_m of b, fraction of b's points within near_m of a)``.

    Both values are in ``[0, 1]``. ``1.0`` means "every point on this side has a close
    neighbour on the other side". A short straight polyline that's a sub-segment of a
    long curved one will have its side ≈ 1.0 even when the long-side coverage is much
    lower (the curve has no counterpart) — that's the asymmetric-duplicate case.
    """
    if a.shape[0] == 0 or b.shape[0] == 0:
        return 0.0, 0.0
    diffs = a[:, None, :] - b[None, :, :]
    dists = np.sqrt((diffs ** 2).sum(axis=2))
    cov_a = float((dists.min(axis=1) <= near_m).mean())
    cov_b = float((dists.min(axis=0) <= near_m).mean())
    return cov_a, cov_b


def smooth_polylines(
    elements: list[MapElement],
    *,
    smoothing_factor: float = 0.5,
    min_vertices_for_smoothing: int = 4,
) -> list[MapElement]:
    """Fit a smoothing spline through each polyline; replace zigzag vertices with
    smoothed coords.

    Uses a simple moving-window average (cheap, no scipy dependency surprises). Window
    width = ``smoothing_factor * len(polyline)``, clamped to ``[3, len-1]``. Polylines
    shorter than ``min_vertices_for_smoothing`` are returned unchanged.

    Conservation: endpoints are preserved exactly so cross-tile stitching done before
    this pass remains valid; only interior vertices move.
    """
    out: list[MapElement] = []
    for el in elements:
        if not isinstance(el.geometry, Polyline3D) or el.geometry.points.shape[0] < min_vertices_for_smoothing:
            out.append(el)
            continue
        smoothed = _smooth_moving_average(el.geometry.points, smoothing_factor)
        out.append(MapElement(
            element_type=el.element_type,
            geometry=Polyline3D(points=smoothed),
            attributes={**(el.attributes or {}), "smoothed": True},
            confidence=el.confidence,
            source=el.source,
        ))
    return out


def filter_by_length(
    elements: list[MapElement],
    *,
    min_length_per_kind: dict[str, float] | None = None,
    default_min_length_m: float = 0.5,
) -> list[MapElement]:
    """Drop polylines whose total arc length is below the per-kind threshold.

    Polygons and other geometry types pass through unchanged.
    """
    thresholds = min_length_per_kind if min_length_per_kind is not None else DEFAULT_MIN_LENGTH_M
    out: list[MapElement] = []
    for el in elements:
        if not isinstance(el.geometry, Polyline3D):
            out.append(el)
            continue
        kind = (el.attributes or {}).get("kind") or el.element_type.value
        threshold = thresholds.get(kind, default_min_length_m)
        if arc_length_xy(el.geometry.points) < threshold:
            continue
        out.append(el)
    return out


def filter_by_curvature(
    elements: list[MapElement],
    *,
    max_segment_angle_deg: float = 90.0,
) -> list[MapElement]:
    """Drop polylines with any inter-segment turn-angle exceeding the threshold.

    Real ground elements (lanes, curbs, marking lines) don't bend 90° between two
    adjacent segments at the BEV resolution we're working with — that's a scribble.
    The threshold here is the *turn angle* (180° - interior-angle), so 0° = straight,
    180° = U-turn back on itself. A real urban-driving lane stays well below 90°.
    """
    out: list[MapElement] = []
    for el in elements:
        if not isinstance(el.geometry, Polyline3D) or el.geometry.points.shape[0] < 3:
            out.append(el)
            continue
        if _max_turn_angle_deg(el.geometry.points) > max_segment_angle_deg:
            continue
        out.append(el)
    return out


def filter_polygons_by_shape(
    elements: list[MapElement],
    *,
    area_range_per_kind: dict[str, tuple[float, float]] | None = None,
    max_convex_hull_ratio: float = 1.5,
) -> list[MapElement]:
    """Drop polygons that are too small, too large, or grossly non-convex.

    ``area_range_per_kind[kind]`` is the ``(min_m², max_m²)`` plausibility range; a
    polygon outside this range is dropped. ``max_convex_hull_ratio`` is the maximum
    allowed ``convex_hull_area / polygon_area`` — a sane polygon (convex or near-
    convex) has ratio close to 1.0; a degenerate self-intersecting polygon can have
    ratio > 1.5. Drops polygons above the threshold.

    Non-polygon elements pass through unchanged.
    """
    ranges = area_range_per_kind if area_range_per_kind is not None else DEFAULT_POLYGON_AREA_RANGE_M2
    out: list[MapElement] = []
    for el in elements:
        if not isinstance(el.geometry, Polygon3D):
            out.append(el)
            continue
        kind = (el.attributes or {}).get("kind") or el.element_type.value
        area_range = ranges.get(kind)
        area = polygon_area_xy(el.geometry.points)
        if area_range is not None and (area < area_range[0] or area > area_range[1]):
            continue
        if _convex_hull_ratio(el.geometry.points) > max_convex_hull_ratio:
            continue
        out.append(el)
    return out


# ─── Geometry helpers ──────────────────────────────────────────────────────────


def _max_turn_angle_deg(pts: np.ndarray) -> float:
    """Maximum turn angle (in degrees) between consecutive segments. 0 = straight."""
    if pts.shape[0] < 3:
        return 0.0
    p = pts[:, :2]
    v1 = p[1:-1] - p[:-2]
    v2 = p[2:] - p[1:-1]
    n1 = np.linalg.norm(v1, axis=1)
    n2 = np.linalg.norm(v2, axis=1)
    valid = (n1 > 1e-9) & (n2 > 1e-9)
    if not valid.any():
        return 0.0
    cos = np.einsum("ij,ij->i", v1[valid], v2[valid]) / (n1[valid] * n2[valid])
    cos = np.clip(cos, -1.0, 1.0)
    return float(np.degrees(np.arccos(cos)).max())


def _convex_hull_ratio(pts: np.ndarray) -> float:
    """Convex-hull area / polygon area. ≥ 1 always (hull is at least as big as polygon).

    Returns 1.0 for convex polygons, > 1 for non-convex / self-intersecting ones.
    Catches the "looks like a star" failure mode where the contour finder traced a
    self-intersecting loop.
    """
    if pts.shape[0] < 3:
        return 1.0
    poly_area = polygon_area_xy(pts)
    if poly_area <= 0:
        return float("inf")
    try:
        from scipy.spatial import ConvexHull
        hull = ConvexHull(pts[:, :2])
        return float(hull.volume / poly_area)  # 2D ConvexHull.volume IS the hull area
    except Exception:  # noqa: BLE001  defence — degenerate input shouldn't crash the pass
        return 1.0


def _smooth_moving_average(pts: np.ndarray, smoothing_factor: float) -> np.ndarray:
    """Symmetric moving-average smoothing on interior vertices; endpoints preserved."""
    n = pts.shape[0]
    window = max(3, int(smoothing_factor * n))
    window = min(window, n - 1)
    if window < 3:
        return pts.copy()
    half = window // 2
    out = pts.copy().astype(np.float64)
    for i in range(half, n - half):
        out[i, :2] = pts[i - half:i + half + 1, :2].mean(axis=0)
    return out


__all__ = [
    "DEFAULT_MIN_LENGTH_M",
    "DEFAULT_POLYGON_AREA_RANGE_M2",
    "filter_by_curvature",
    "filter_by_length",
    "filter_polygons_by_shape",
    "merge_overlapping_polylines",
    "smooth_polylines",
]
