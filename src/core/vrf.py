"""Vehicle reference frame (VRF) ↔ UTM coordinate transforms.

The vehicle reference frame is centered at the sample pose with +x along the vehicle's
heading direction and +y to the vehicle's left. UTM is the dataset's east/north grid.
Both transforms are pure 2D rotate-translate (z is passed through unchanged) — independent
of any specific modality or branch, and used at every seam where geometry crosses between
the world frame (UTM, dataset-side) and the branch-internal frame (VRF, model-side).

Used by:

- Per-element ground-truth extractors (UTM GT → VRF target).
- Query-based detection heads' inference path (VRF prediction → UTM ``MapElement``).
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


__all__ = ["utm_to_vrf", "vrf_to_utm"]
