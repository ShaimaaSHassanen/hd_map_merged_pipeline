"""BEV-pixel target rasterization for the ground branch.

Bridge between UTM ground-truth ``MapElement`` geometries and the BEV-pixel binary masks the
detector + per-class classifier heads consume during training.

For each sample, we build:
- ``curbs_mask`` — binary BEV mask over CURB polylines.
- ``marking_line_mask`` — binary BEV mask over **all** MARKING_LINE polylines (any kind).
- ``marking_line_classes`` — dict ``{class_name: binary_mask}`` per class registered on the
  marking_line classifier (e.g. ``solid``, ``dashed``, ``stop_line``).
- ``marking_polygon_mask`` — binary BEV mask over **all** MARKING_POLYGON polygons.
- ``marking_polygon_classes`` — dict ``{class_name: binary_mask}`` per class registered on the
  marking_polygon classifier (e.g. ``pedestrian_crossing``, ``chevron``, ``arrow_left``, …).

Coordinate path: GT geometry (UTM) → VRF (translate by pose + rotate by -yaw) → BEV pixel
indices (origin at center, x-forward → image-up, y-left → image-left, 0.05 m/px). Matches
``data/transforms/bev_project.project_to_bev`` exactly so heads and targets share the same frame.
"""
from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import torch

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from data.sample import Sample
from loaders.bev_image import BEV_HALF_EXTENT_M, BEV_RESOLUTION_M, BEV_SIZE_PX


def utm_to_bev_pixels(
    points_utm_xy: np.ndarray,
    pose_x: float,
    pose_y: float,
    yaw_deg: float,
    image_size: int = BEV_SIZE_PX,
    half_extent_m: float = BEV_HALF_EXTENT_M,
    resolution_m: float = BEV_RESOLUTION_M,
) -> np.ndarray:
    """Project UTM ``(N, 2)`` xy points to BEV pixel ``(row, col)`` integer indices.

    Mirrors ``data/transforms/bev_project.project_to_bev``: rotate by ``-yaw`` so vehicle
    heading aligns with +x in VRF, then map ``(x_vrf, y_vrf)`` → ``(row, col)`` such that
    pixel (0, 0) is at VRF ``(+half_extent, +half_extent)``.
    """
    pts = np.asarray(points_utm_xy, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2:
        raise ValueError(f"expected (N, 2) xy points; got {pts.shape}")

    dx = pts[:, 0] - pose_x
    dy = pts[:, 1] - pose_y
    yaw_rad = np.deg2rad(yaw_deg)
    cos_y, sin_y = np.cos(-yaw_rad), np.sin(-yaw_rad)
    x_vrf = cos_y * dx - sin_y * dy
    y_vrf = sin_y * dx + cos_y * dy

    row = ((half_extent_m - x_vrf) / resolution_m).astype(np.int32)
    col = ((half_extent_m - y_vrf) / resolution_m).astype(np.int32)
    return np.stack([row, col], axis=1)


def rasterize_polyline(
    polyline: Polyline3D,
    pose_x: float,
    pose_y: float,
    yaw_deg: float,
    line_width_px: int = 2,
    image_size: int = BEV_SIZE_PX,
) -> np.ndarray:
    """Rasterize a Polyline3D to a ``(image_size, image_size)`` ``uint8`` mask (0 / 1)."""
    pixels = utm_to_bev_pixels(polyline.points[:, :2], pose_x, pose_y, yaw_deg, image_size=image_size)
    mask = np.zeros((image_size, image_size), dtype=np.uint8)
    _draw_polyline_segments(mask, pixels, line_width_px)
    return mask


def rasterize_polygon(
    polygon: Polygon3D,
    pose_x: float,
    pose_y: float,
    yaw_deg: float,
    image_size: int = BEV_SIZE_PX,
) -> np.ndarray:
    """Rasterize a Polygon3D (filled) to a ``(image_size, image_size)`` ``uint8`` mask (0 / 1)."""
    pixels = utm_to_bev_pixels(polygon.points[:, :2], pose_x, pose_y, yaw_deg, image_size=image_size)
    mask = np.zeros((image_size, image_size), dtype=np.uint8)
    _fill_polygon(mask, pixels)
    return mask


def build_targets(
    sample: Sample,
    marking_line_classes: list[str],
    marking_polygon_classes: list[str],
    image_size: int = BEV_SIZE_PX,
    line_width_px: int = 2,
) -> dict[str, torch.Tensor]:
    """Build per-head BEV target tensors for a single ``Sample``.

    Returns a dict (all tensors are ``(image_size, image_size)`` ``float32`` 0/1 unless noted):
    - ``curbs``: binary mask of curb polylines
    - ``marking_line``: binary mask of any line marking
    - ``marking_line_classes``: ``{class_name: binary mask}`` (per-class, only positives)
    - ``marking_polygon``: binary mask of any polygon marking
    - ``marking_polygon_classes``: ``{class_name: binary mask}``

    ``image_size`` propagates to a derived ``half_extent_m = image_size * BEV_RESOLUTION_M / 2``
    so that smaller targets correctly correspond to a smaller BEV crop (cropping ±25.6 m to
    ±12.8 m when ``image_size`` drops from 1024 to 512). Resolution stays at 0.05 m/px.
    """
    gt_elements = sample.require_gt(where="build_targets")

    pose = sample.sample_pose
    px, py, yaw = pose.x_utm, pose.y_utm, pose.yaw_deg
    half_extent_m = image_size * BEV_RESOLUTION_M / 2.0

    curbs_mask = np.zeros((image_size, image_size), dtype=np.uint8)
    line_mask = np.zeros((image_size, image_size), dtype=np.uint8)
    poly_mask = np.zeros((image_size, image_size), dtype=np.uint8)
    line_class_masks = {c: np.zeros((image_size, image_size), dtype=np.uint8) for c in marking_line_classes}
    poly_class_masks = {c: np.zeros((image_size, image_size), dtype=np.uint8) for c in marking_polygon_classes}

    for el in gt_elements:
        kind = el.kind
        if el.element_type is ElementType.CURB:
            if isinstance(el.geometry, Polyline3D):
                _add_polyline(curbs_mask, el.geometry, px, py, yaw, line_width_px, half_extent_m)
        elif el.element_type is ElementType.MARKING_LINE:
            if isinstance(el.geometry, Polyline3D):
                _add_polyline(line_mask, el.geometry, px, py, yaw, line_width_px, half_extent_m)
                if kind in line_class_masks:
                    _add_polyline(line_class_masks[kind], el.geometry, px, py, yaw, line_width_px, half_extent_m)
        elif el.element_type is ElementType.MARKING_POLYGON:
            if isinstance(el.geometry, Polygon3D):
                _add_polygon(poly_mask, el.geometry, px, py, yaw, half_extent_m)
                if kind in poly_class_masks:
                    _add_polygon(poly_class_masks[kind], el.geometry, px, py, yaw, half_extent_m)

    return {
        "curbs": _to_float_tensor(curbs_mask),
        "marking_line": _to_float_tensor(line_mask),
        "marking_line_classes": {c: _to_float_tensor(m) for c, m in line_class_masks.items()},
        "marking_polygon": _to_float_tensor(poly_mask),
        "marking_polygon_classes": {c: _to_float_tensor(m) for c, m in poly_class_masks.items()},
    }


def build_targets_batch(
    samples: Iterable[Sample],
    marking_line_classes: list[str],
    marking_polygon_classes: list[str],
    image_size: int = BEV_SIZE_PX,
    line_width_px: int = 2,
) -> dict[str, torch.Tensor]:
    """Stack per-sample targets into batched tensors. Outputs are ``(B, H, W)`` floats and
    nested dicts of ``(B, H, W)`` per class.
    """
    per_sample = [build_targets(s, marking_line_classes, marking_polygon_classes, image_size, line_width_px) for s in samples]
    if not per_sample:
        return {}
    out: dict[str, torch.Tensor | dict[str, torch.Tensor]] = {}
    for key in ("curbs", "marking_line", "marking_polygon"):
        out[key] = torch.stack([p[key] for p in per_sample], dim=0)
    for group_key, classes in (
        ("marking_line_classes", marking_line_classes),
        ("marking_polygon_classes", marking_polygon_classes),
    ):
        out[group_key] = {c: torch.stack([p[group_key][c] for p in per_sample], dim=0) for c in classes}
    return out


def build_road_topology_targets(
    sample: Sample,
    image_size: int = BEV_SIZE_PX,
    lane_brush_px: int = 6,
) -> dict[str, torch.Tensor]:
    """Per-pixel road affinity + heading targets for the ``road_topology`` head.

    Rasterizes ``LANE`` centerlines (``Lanes_Ordinary.json`` / ``Lanes_Temporary.json``) into:

    - ``road_affinity``: ``(image_size, image_size)`` ``float32`` 0/1 mask — where lanes exist.
    - ``heading_sin`` / ``heading_cos``: ``(image_size, image_size)`` ``float32`` per-pixel
      heading components in BEV-frame (sin / cos of the local lane tangent angle in pixel
      coordinates). Outside the road affinity mask both fields are 0.
    - ``heading_mask``: ``(image_size, image_size)`` ``float32`` mask gating the heading loss.

    The brush (``lane_brush_px``) is wider than the marking-line brush since lanes encode
    drivable region rather than narrow stripes; 6 px ≈ 30 cm at 0.05 m/px which matches a
    half-lane width. Tune per dataset.
    """
    gt_elements = sample.require_gt(where="build_road_topology_targets")
    pose = sample.sample_pose
    px, py, yaw = pose.x_utm, pose.y_utm, pose.yaw_deg
    half_extent_m = image_size * BEV_RESOLUTION_M / 2.0

    affinity = np.zeros((image_size, image_size), dtype=np.uint8)
    sin_field = np.zeros((image_size, image_size), dtype=np.float32)
    cos_field = np.zeros((image_size, image_size), dtype=np.float32)

    for el in gt_elements:
        if el.element_type is not ElementType.LANE:
            continue
        if not isinstance(el.geometry, Polyline3D):
            continue
        pixels = utm_to_bev_pixels(
            el.geometry.points[:, :2], px, py, yaw,
            image_size=image_size, half_extent_m=half_extent_m,
        )
        _stamp_lane_with_heading(affinity, sin_field, cos_field, pixels, lane_brush_px)

    return {
        "road_affinity": _to_float_tensor(affinity),
        "heading_sin": torch.from_numpy(sin_field),
        "heading_cos": torch.from_numpy(cos_field),
        "heading_mask": _to_float_tensor(affinity),
    }


def build_road_topology_targets_batch(
    samples: Iterable[Sample],
    image_size: int = BEV_SIZE_PX,
    lane_brush_px: int = 6,
) -> dict[str, torch.Tensor]:
    """Batched ``build_road_topology_targets``. Returns ``(B, H, W)`` tensors per key."""
    per_sample = [build_road_topology_targets(s, image_size, lane_brush_px) for s in samples]
    if not per_sample:
        return {}
    return {k: torch.stack([p[k] for p in per_sample], dim=0) for k in per_sample[0].keys()}


def _stamp_lane_with_heading(
    affinity: np.ndarray,
    sin_field: np.ndarray,
    cos_field: np.ndarray,
    pixels: np.ndarray,
    brush_px: int,
) -> None:
    """Draw a polyline as a fat brush, stamping the local heading into sin / cos fields."""
    if pixels.shape[0] < 2:
        return
    h, w = affinity.shape
    for i in range(pixels.shape[0] - 1):
        r0, c0 = int(pixels[i, 0]), int(pixels[i, 1])
        r1, c1 = int(pixels[i + 1, 0]), int(pixels[i + 1, 1])
        # Heading in pixel coordinates: row decreases as we move forward in VRF +x, so flip
        # the row delta sign so heading_cos > 0 for "vehicle forward".
        dr = -(r1 - r0)
        dc = c1 - c0
        norm = (dr * dr + dc * dc) ** 0.5
        if norm < 1e-6:
            continue
        s = dr / norm
        c = dc / norm
        for r, col in _bresenham(r0, c0, r1, c1):
            r_lo = max(0, r - brush_px)
            r_hi = min(h, r + brush_px + 1)
            c_lo = max(0, col - brush_px)
            c_hi = min(w, col + brush_px + 1)
            if r_lo < r_hi and c_lo < c_hi:
                affinity[r_lo:r_hi, c_lo:c_hi] = 1
                sin_field[r_lo:r_hi, c_lo:c_hi] = s
                cos_field[r_lo:r_hi, c_lo:c_hi] = c


# ---------------------------------------------------------------------------
# Drawing primitives — pure numpy, no external rasterizer needed for MVP.
# ---------------------------------------------------------------------------


def _add_polyline(
    mask: np.ndarray,
    polyline: Polyline3D,
    px: float,
    py: float,
    yaw: float,
    width_px: int,
    half_extent_m: float = BEV_HALF_EXTENT_M,
) -> None:
    pixels = utm_to_bev_pixels(
        polyline.points[:, :2], px, py, yaw,
        image_size=mask.shape[0], half_extent_m=half_extent_m,
    )
    _draw_polyline_segments(mask, pixels, width_px)


def _add_polygon(
    mask: np.ndarray,
    polygon: Polygon3D,
    px: float,
    py: float,
    yaw: float,
    half_extent_m: float = BEV_HALF_EXTENT_M,
) -> None:
    pixels = utm_to_bev_pixels(
        polygon.points[:, :2], px, py, yaw,
        image_size=mask.shape[0], half_extent_m=half_extent_m,
    )
    _fill_polygon(mask, pixels)


def _draw_polyline_segments(mask: np.ndarray, pixels: np.ndarray, width_px: int) -> None:
    """Bresenham line draw with a square brush of size ``(2*width_px + 1)``."""
    if pixels.shape[0] < 2:
        return
    h, w = mask.shape
    for i in range(pixels.shape[0] - 1):
        r0, c0 = int(pixels[i, 0]), int(pixels[i, 1])
        r1, c1 = int(pixels[i + 1, 0]), int(pixels[i + 1, 1])
        for r, c in _bresenham(r0, c0, r1, c1):
            _stamp(mask, r, c, width_px, h, w)


def _bresenham(r0: int, c0: int, r1: int, c1: int):
    dr = abs(r1 - r0)
    dc = abs(c1 - c0)
    sr = 1 if r0 < r1 else -1
    sc = 1 if c0 < c1 else -1
    err = dr - dc
    r, c = r0, c0
    while True:
        yield r, c
        if r == r1 and c == c1:
            break
        e2 = 2 * err
        if e2 > -dc:
            err -= dc
            r += sr
        if e2 < dr:
            err += dr
            c += sc


def _stamp(mask: np.ndarray, r: int, c: int, width_px: int, h: int, w: int) -> None:
    r_lo = max(0, r - width_px)
    r_hi = min(h, r + width_px + 1)
    c_lo = max(0, c - width_px)
    c_hi = min(w, c + width_px + 1)
    if r_lo < r_hi and c_lo < c_hi:
        mask[r_lo:r_hi, c_lo:c_hi] = 1


def _fill_polygon(mask: np.ndarray, pixels: np.ndarray) -> None:
    """Scanline polygon fill in pure numpy. ``pixels`` is ``(N, 2)`` ``(row, col)`` indices."""
    if pixels.shape[0] < 3:
        return
    h, w = mask.shape
    rows = pixels[:, 0]
    r_min = max(0, int(rows.min()))
    r_max = min(h - 1, int(rows.max()))
    if r_min > r_max:
        return
    for row in range(r_min, r_max + 1):
        cols = _polygon_intersections_at_row(pixels, row)
        if not cols:
            continue
        cols.sort()
        # Pair-wise fill: enter, exit, enter, exit ...
        for i in range(0, len(cols) - 1, 2):
            c_lo = max(0, int(cols[i]))
            c_hi = min(w - 1, int(cols[i + 1]))
            if c_lo <= c_hi:
                mask[row, c_lo : c_hi + 1] = 1


def _polygon_intersections_at_row(pixels: np.ndarray, row: int) -> list[float]:
    """Return column intersections of polygon edges with a horizontal scanline at ``row``."""
    intersections: list[float] = []
    n = pixels.shape[0]
    for i in range(n):
        r0, c0 = pixels[i]
        r1, c1 = pixels[(i + 1) % n]
        if r0 == r1:
            continue  # parallel edge — skip
        # Half-open interval to avoid double-counting vertices: (min_r, max_r]
        r_min, r_max = min(r0, r1), max(r0, r1)
        if not (r_min < row <= r_max):
            continue
        t = (row - r0) / (r1 - r0)
        intersections.append(c0 + t * (c1 - c0))
    return intersections


def _to_float_tensor(mask: np.ndarray) -> torch.Tensor:
    return torch.from_numpy(mask.astype(np.float32))


__all__ = [
    "build_road_topology_targets",
    "build_road_topology_targets_batch",
    "build_targets",
    "build_targets_batch",
    "rasterize_polygon",
    "rasterize_polyline",
    "utm_to_bev_pixels",
]
