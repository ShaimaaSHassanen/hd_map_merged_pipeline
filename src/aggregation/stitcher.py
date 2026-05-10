"""Stitch polylines that span tile boundaries.

Polylines extracted in adjacent tiles' halo regions describe the **same** real-world
element observed from each side of the boundary. The stitcher matches them by:

1. Finding endpoints near tile boundaries (within ``halo_m`` of any side).
2. Searching for an endpoint in a neighbouring tile within ``stitch_distance_m`` and
   with compatible heading.
3. Concatenating the two polylines into one.

Polygons aren't stitched (closed shapes don't span boundaries cleanly; if a polygon
straddles a tile boundary it's already a contour found by both tiles' processing
regions and we de-duplicate by IoU instead).
"""
from __future__ import annotations

import numpy as np

from core.element import MapElement
from core.geometry import Polyline3D


def stitch_across_tile_boundaries(
    elements: list[MapElement],
    *,
    stitch_distance_m: float = 1.0,
    heading_dot_min: float = 0.7,
) -> list[MapElement]:
    """Greedy stitch: find endpoint pairs that look like the same lane crossing a
    tile boundary; concatenate them into a single polyline.

    The greedy pairing is iterative — after each merge, the resulting longer polyline
    is added back to the candidate pool so its new endpoint can chain into a third
    tile's segment. Termination: when a full pass produces no new merges.

    ``heading_dot_min`` requires the from-polyline's tangent at the endpoint to align
    with the to-polyline's tangent within ``arccos(0.7) ≈ 45°`` — prevents accidentally
    merging two parallel lanes whose endpoints happen to be close.
    """
    polylines = [el for el in elements if isinstance(el.geometry, Polyline3D)]
    others = [el for el in elements if not isinstance(el.geometry, Polyline3D)]

    pool: list[MapElement] = list(polylines)
    while True:
        merged_idx = _greedy_merge_pass(
            pool, stitch_distance_m=stitch_distance_m, heading_dot_min=heading_dot_min,
        )
        if merged_idx is None:
            break
        i, j, merged_element = merged_idx
        # Drop the two source elements (high index first to keep low index valid), insert merged.
        if i > j:
            i, j = j, i
        pool.pop(j)
        pool.pop(i)
        pool.append(merged_element)
    return pool + others


def _greedy_merge_pass(
    polylines: list[MapElement],
    *,
    stitch_distance_m: float,
    heading_dot_min: float,
) -> tuple[int, int, MapElement] | None:
    """Find the best stitch pair on this pass; returns ``(i, j, merged)`` or ``None``.

    "Best" = closest matching pair under the constraints. One pair per pass keeps the
    behaviour deterministic and easy to reason about; the outer loop iterates until
    no further merges are possible.
    """
    best: tuple[float, int, int, MapElement] | None = None
    n = len(polylines)
    for i in range(n):
        a = polylines[i]
        a_pts = a.geometry.points
        if a_pts.shape[0] < 2:
            continue
        for j in range(i + 1, n):
            b = polylines[j]
            b_pts = b.geometry.points
            if b_pts.shape[0] < 2:
                continue
            # Only stitch elements of the same class (kind attribute).
            if (a.attributes or {}).get("kind") != (b.attributes or {}).get("kind"):
                continue
            best_for_pair = _best_endpoint_match(
                a_pts, b_pts,
                stitch_distance_m=stitch_distance_m, heading_dot_min=heading_dot_min,
            )
            if best_for_pair is None:
                continue
            distance, merged_pts = best_for_pair
            if best is None or distance < best[0]:
                merged_element = MapElement(
                    element_type=a.element_type,
                    geometry=Polyline3D(points=merged_pts),
                    attributes={**(a.attributes or {}), "stitched": True},
                    confidence=float(min(a.confidence, b.confidence)),
                    source=a.source,
                )
                best = (distance, i, j, merged_element)
    if best is None:
        return None
    _, i, j, merged_element = best
    return (i, j, merged_element)


def _best_endpoint_match(
    a: np.ndarray, b: np.ndarray, *,
    stitch_distance_m: float, heading_dot_min: float,
) -> tuple[float, np.ndarray] | None:
    """Return the closest (distance, merged_polyline_pts) over the four endpoint pairings.

    Four orientations of the merge: a-end → b-start, a-end → b-end, a-start → b-start,
    a-start → b-end. Each requires reversing a or b to align them head-to-tail.
    """
    best: tuple[float, np.ndarray] | None = None
    for a_reversed in (False, True):
        for b_reversed in (False, True):
            a_oriented = a[::-1] if a_reversed else a
            b_oriented = b[::-1] if b_reversed else b
            tail = a_oriented[-1, :2]
            head = b_oriented[0, :2]
            d = float(np.linalg.norm(tail - head))
            if d > stitch_distance_m:
                continue
            # Heading compatibility: tangent at a's tail vs tangent at b's head should align.
            tangent_a = a_oriented[-1, :2] - a_oriented[-2, :2]
            tangent_b = b_oriented[1, :2] - b_oriented[0, :2]
            dot = _cosine(tangent_a, tangent_b)
            if dot < heading_dot_min:
                continue
            merged = np.vstack([a_oriented, b_oriented])
            if best is None or d < best[0]:
                best = (d, merged)
    return best


def _cosine(u: np.ndarray, v: np.ndarray) -> float:
    """Cosine of the angle between two 2D vectors; returns 0 for either-zero inputs."""
    nu, nv = float(np.linalg.norm(u)), float(np.linalg.norm(v))
    if nu == 0.0 or nv == 0.0:
        return 0.0
    return float(np.dot(u, v) / (nu * nv))


__all__ = ["stitch_across_tile_boundaries"]
