"""Vehicle reference frame (VRF) ↔ UTM coordinate transforms.

The vehicle reference frame is centered at the sample pose with +x along the vehicle's
heading direction and +y to the vehicle's left. UTM is the dataset's east/north grid.
Both transforms are pure 2D rotate-translate (z is passed through unchanged) — independent
of any specific modality or branch, and used at every seam where geometry crosses between
the world frame (UTM, dataset-side) and the branch-internal frame (VRF, model-side).

This module also exposes the composed BEV-pixel helpers ``utm_to_bev_pixel`` and
``bev_pixel_to_utm`` that fold the VRF rotate-translate together with the BEV pixel
projection in :mod:`loaders.bev_image`. Centralizing the two-step composition removes
the recurring "UTM → VRF → pixel" / "pixel → VRF → UTM" inlined idiom across heads,
GT rasterization, and the offline aggregator.

Used by:

- Per-element ground-truth extractors (UTM GT → VRF target).
- Query-based detection heads' inference path (VRF prediction → UTM ``MapElement``).
- The unified-seg head's deterministic post-processing (pixel skeletons → UTM polylines).
- The offline raster aggregator's tile extractor (:mod:`aggregation.extractor`).
- Aerial / camera modality target extractors and inference paths once those branches land.
"""
from __future__ import annotations

import numpy as np


def utm_to_vrf(
    points_utm: np.ndarray,
    pose_x: float,
    pose_y: float,
    yaw_deg: float,
) -> np.ndarray:
    """Project UTM ``(N, 3)`` xyz points to vehicle reference frame ``(N, 3)``.

    Translates by the pose origin then rotates by ``-yaw`` so vehicle heading aligns with
    +x in VRF. z is passed through unchanged (sample-pose z is rarely meaningful for
    HD-map ground truth; the rotation is purely 2D).
    """
    pts = np.asarray(points_utm, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError(f"expected (N, 3) xyz points; got {pts.shape}")
    dx = pts[:, 0] - pose_x
    dy = pts[:, 1] - pose_y
    yaw_rad = np.deg2rad(yaw_deg)
    cos_y, sin_y = np.cos(-yaw_rad), np.sin(-yaw_rad)
    x_vrf = cos_y * dx - sin_y * dy
    y_vrf = sin_y * dx + cos_y * dy
    return np.stack([x_vrf, y_vrf, pts[:, 2]], axis=1)


def vrf_to_utm(
    points_vrf: np.ndarray,
    pose_x: float,
    pose_y: float,
    yaw_deg: float,
) -> np.ndarray:
    """Inverse of :func:`utm_to_vrf` — used at inference to convert query-decoded geometry."""
    pts = np.asarray(points_vrf, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError(f"expected (N, 3) xyz points; got {pts.shape}")
    yaw_rad = np.deg2rad(yaw_deg)
    cos_y, sin_y = np.cos(yaw_rad), np.sin(yaw_rad)
    x_utm = pose_x + cos_y * pts[:, 0] - sin_y * pts[:, 1]
    y_utm = pose_y + sin_y * pts[:, 0] + cos_y * pts[:, 1]
    return np.stack([x_utm, y_utm, pts[:, 2]], axis=1)


def utm_to_bev_pixel(utm_xyz: np.ndarray, pose) -> np.ndarray:
    """Project UTM ``(N, 3)`` xyz to BEV ``(N, 2)`` ``(col, row)`` pixel coords.

    Composes :func:`utm_to_vrf` with :func:`loaders.bev_image.vrf_to_pixel`. Returns
    integer-pixel space (caller can ``.astype(np.int32)`` for ``cv2.polylines``). Used
    by every site that rasterizes UTM geometry into the per-sample BEV — GT
    rasterization, visualizer overlay, anything that needs pixel coords for a single
    sample's frame.
    """
    from loaders.bev_image import vrf_to_pixel
    vrf_xyz = utm_to_vrf(utm_xyz, pose.x_utm, pose.y_utm, pose.yaw_deg)
    return vrf_to_pixel(vrf_xyz[:, :2])


def bev_pixel_to_utm(pixel_xy: np.ndarray, pose) -> np.ndarray:
    """Inverse of :func:`utm_to_bev_pixel` — BEV ``(N, 2)`` pixel coords → UTM ``(N, 3)`` xyz.

    Composes the inverse pixel-to-VRF projection (z is implicit at 0; BEV is 2.5D, the
    vertical channel encodes height not vertex z) with :func:`vrf_to_utm`. Used by
    every site that lifts pixel-space output back to UTM — head inference, aggregation
    extraction, deterministic post-processing.
    """
    from heads._seg_postprocess import pixel_polyline_to_vrf
    vrf_xyz = pixel_polyline_to_vrf(pixel_xy)
    return vrf_to_utm(vrf_xyz, pose.x_utm, pose.y_utm, pose.yaw_deg)


__all__ = ["bev_pixel_to_utm", "utm_to_bev_pixel", "utm_to_vrf", "vrf_to_utm"]
