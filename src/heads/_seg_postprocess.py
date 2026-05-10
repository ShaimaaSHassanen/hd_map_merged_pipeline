"""Deterministic mask → vector post-processing for the unified-segmentation head.

Three primitives, each operating on a single binary mask (one element class at a time):

- :func:`skeletonize_to_polylines` — binary mask → list of polylines (one per connected
  component). Uses :func:`skimage.morphology.skeletonize` to thin the mask to a 1-pixel-wide
  centerline, labels connected components, then walks each component's pixels in spatial
  order to produce a polyline. Used for line-shaped element kinds (curbs, lane markings,
  lane centerlines).

- :func:`contour_to_polygons` — binary mask → list of polygon vertex arrays. Uses
  :func:`cv2.findContours` (RETR_EXTERNAL + CHAIN_APPROX_TC89_L1) which is the standard
  fast contour finder. Used for polygon-shaped element kinds (pedestrian crossings,
  arrows, chevrons).

- :func:`pixel_polyline_to_vrf` / :func:`pixel_polygon_to_vrf` — invert the BEV
  pixel → VRF projection from :func:`loaders.bev_image.vrf_to_pixel`. Outputs ``(M, 3)``
  VRF xyz with ``z = 0`` (BEV is 2.5D — z is implicit at ground level).

All three are pure NumPy / OpenCV / scikit-image — no learned weights, no torch tensors,
fast enough to run in the inference loop without dominating per-sample latency. Heads
call these from :meth:`forward_inference` after extracting per-class masks from the
SegFormer's softmax output.
"""
from __future__ import annotations

import cv2
import numpy as np
from skimage.measure import label
from skimage.morphology import skeletonize

from core.geometry import unique_vertex_count
from loaders.bev_image import BEV_HALF_EXTENT_M, BEV_RESOLUTION_M, BEV_SIZE_PX


def skeletonize_to_polylines(
    mask: np.ndarray,
    *,
    min_length_px: int = 5,
    simplify_tolerance_px: float = 1.0,
    split_branches: bool = False,
) -> list[np.ndarray]:
    """Binary mask → list of ``(M, 2)`` pixel-coord polylines, one per connected component.

    ``mask`` is a 2-D bool/uint8 array of shape ``(H, W)``. Returns one polyline per
    skeleton-connected blob, with ``< min_length_px`` blobs filtered out as noise.
    Each polyline's vertices are ordered along the skeleton via a greedy nearest-neighbor
    walk from the longest endpoint, then simplified to ``simplify_tolerance_px`` pixels
    via Ramer-Douglas-Peucker (`cv2.approxPolyDP`).

    ``split_branches=True`` removes branch-point pixels (skeleton pixels with > 2
    8-connected neighbours) BEFORE connected-components labelling, so a Y-junction in
    the skeleton becomes three separate polyline segments instead of one tangled walk.
    Used by the offline aggregator where junction topology matters; the per-sample
    head leaves it ``False`` because per-frame junctions are usually too small to be
    visible at sample scale.

    Returns an empty list if the mask is empty or every blob is too small.
    """
    if mask.dtype != np.uint8:
        mask = mask.astype(np.uint8)
    if mask.sum() == 0:
        return []
    skeleton = skeletonize(mask > 0).astype(np.uint8)
    if split_branches:
        neighbours = _count_skeleton_neighbours(skeleton)
        skeleton = skeleton.copy()
        skeleton[(skeleton.astype(bool)) & (neighbours > 2)] = 0
    labeled, n_components = label(skeleton, connectivity=2, return_num=True)
    out: list[np.ndarray] = []
    for comp_id in range(1, n_components + 1):
        ys, xs = np.where(labeled == comp_id)
        if ys.size < min_length_px:
            continue
        ordered = _walk_skeleton_pixels(np.stack([xs, ys], axis=1))
        if ordered.shape[0] < 2:
            continue
        # Simplify via Douglas-Peucker; ``cv2.approxPolyDP`` expects (N, 1, 2) int32.
        as_cv = ordered.astype(np.int32).reshape(-1, 1, 2)
        simplified = cv2.approxPolyDP(as_cv, simplify_tolerance_px, closed=False)
        out.append(simplified.reshape(-1, 2).astype(np.float64))
    return out


def _count_skeleton_neighbours(skel: np.ndarray) -> np.ndarray:
    """For each pixel, count 8-connected neighbours that are also skeleton pixels.

    Used to detect branch points (count > 2) and endpoints (count == 1). The 3x3
    convolution sums the centre + 8 neighbours, then we subtract the centre back out.
    """
    from scipy.ndimage import convolve
    skel_b = skel.astype(np.uint8)
    kernel = np.ones((3, 3), dtype=np.uint8)
    total = convolve(skel_b, kernel, mode="constant", cval=0)
    return total - skel_b


def contour_to_polygons(
    mask: np.ndarray,
    *,
    min_area_px: int = 20,
    simplify_tolerance_px: float = 1.0,
) -> list[np.ndarray]:
    """Binary mask → list of ``(M, 2)`` pixel-coord polygons, one per external contour.

    Uses ``cv2.findContours`` with ``RETR_EXTERNAL`` (no holes) and
    ``CHAIN_APPROX_TC89_L1`` (Teh-Chin chain approximation — same shape, fewer vertices
    than ``CHAIN_APPROX_NONE``). Drops contours below ``min_area_px`` as noise. Each
    contour is further simplified via Ramer-Douglas-Peucker.

    Polygons that collapse to fewer than 3 unique vertices after simplification are
    discarded — they're degenerate (a segment or a point) and downstream consumers
    (notably ``shapely.geometry.Polygon``, used by the IoU metric) reject them with
    ``ValueError: A linearring requires at least 4 coordinates`` when constructing the
    closing linearring. Filtering here rather than at the metric boundary keeps emitted
    ``Polygon3D`` elements semantically valid.

    Returns an empty list when the mask is empty, every blob is too small, or every
    contour collapses to a degenerate polygon.
    """
    if mask.dtype != np.uint8:
        mask = mask.astype(np.uint8)
    if mask.sum() == 0:
        return []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_TC89_L1)
    out: list[np.ndarray] = []
    for contour in contours:
        if cv2.contourArea(contour) < min_area_px:
            continue
        simplified = cv2.approxPolyDP(contour, simplify_tolerance_px, closed=True)
        pts = simplified.reshape(-1, 2).astype(np.float64)
        if unique_vertex_count(pts, tol=1.0) < 3:
            continue
        out.append(pts)
    return out


def pixel_polyline_to_vrf(pixel_xy: np.ndarray) -> np.ndarray:
    """Invert :func:`loaders.bev_image.vrf_to_pixel` for ``(N, 2)`` pixel coords.

    Returns ``(N, 3)`` VRF xyz with ``z = 0`` (BEV is 2.5D — vertical extent is encoded in
    the BEV channels, not in the geometry; ground elements have ``z ≈ 0`` by definition).
    """
    centre = BEV_SIZE_PX / 2.0
    vrf_y = (centre - pixel_xy[:, 0]) * BEV_RESOLUTION_M
    vrf_x = (centre - pixel_xy[:, 1]) * BEV_RESOLUTION_M
    z = np.zeros(pixel_xy.shape[0])
    return np.stack([vrf_x, vrf_y, z], axis=1)


def _walk_skeleton_pixels(pixels: np.ndarray) -> np.ndarray:
    """Order skeleton pixels along the skeleton via greedy nearest-neighbor from an endpoint.

    Skeleton-pixel arrays are unordered (the result of ``np.where``). For a polyline-shaped
    skeleton (1-pixel-wide), the right ordering is "start at one endpoint, walk to the
    nearest unvisited neighbor each step." Endpoints are the two pixels with exactly one
    neighbor in the skeleton; we pick the one that produces the longest walk.

    Branch points (e.g., T-intersections) are an unsolved case here — the walk takes the
    nearest pixel, which may visit only one branch. For the segmentation fallback this is
    acceptable; producing perfect topology at branch points is what the query-based
    architecture is for.
    """
    if pixels.shape[0] < 2:
        return pixels
    # Greedy walk from the pixel with the leftmost x as a deterministic starting point.
    visited = np.zeros(pixels.shape[0], dtype=bool)
    start_idx = int(np.argmin(pixels[:, 0]))
    visited[start_idx] = True
    order = [start_idx]
    while True:
        current = pixels[order[-1]]
        # Distance from current to every unvisited pixel
        diffs = pixels - current
        dists = np.linalg.norm(diffs, axis=1)
        dists[visited] = np.inf
        nxt = int(np.argmin(dists))
        if not np.isfinite(dists[nxt]):
            break
        # Stop walking if the next pixel is too far away — likely a separate skeleton blob
        # that didn't get split by `label` (e.g. diagonal connectivity edge case).
        if dists[nxt] > 3.0:
            break
        visited[nxt] = True
        order.append(nxt)
    return pixels[order]


__all__ = [
    "contour_to_polygons",
    "pixel_polyline_to_vrf",
    "skeletonize_to_polylines",
]
