"""Crop a UTM-frame point cloud to the ego vehicle's VRF (x-forward, y-left, z-up)."""
from __future__ import annotations

import numpy as np

from core.geometry import CropExtent3D
from data.point_cloud import PointCloud


def crop_to_vrf(
    pc: PointCloud,
    pose_x: float,
    pose_y: float,
    yaw_deg: float,
    extent: CropExtent3D = CropExtent3D(),
) -> PointCloud:
    """Translate to pose origin, rotate by ``-yaw`` so vehicle heading aligns with +x, then crop.

    The 3DHD ``Yaw_deg`` convention is degrees clockwise from north. We rotate by the negative
    so that "forward in vehicle" becomes the +x axis in VRF.
    """
    if pc.frame == "vrf":
        raise ValueError("Point cloud is already in VRF; cropping again is unsupported")

    dx = pc.x - pose_x
    dy = pc.y - pose_y

    yaw_rad = np.deg2rad(yaw_deg)
    cos_y = np.cos(-yaw_rad)
    sin_y = np.sin(-yaw_rad)
    x_v = cos_y * dx - sin_y * dy
    y_v = sin_y * dx + cos_y * dy
    z_v = pc.z.copy()

    mask = (
        (x_v >= extent.x_min)
        & (x_v <= extent.x_max)
        & (y_v >= extent.y_min)
        & (y_v <= extent.y_max)
        & (z_v >= extent.z_min - 1e6)  # z filtering happens after normalize; large window here
        & (z_v <= extent.z_max + 1e6)
    )

    return PointCloud(
        x=x_v[mask],
        y=y_v[mask],
        z=z_v[mask],
        intensity=pc.intensity[mask],
        is_ground=pc.is_ground[mask],
        frame="vrf",
        crs=pc.crs,
        ground_z_estimate=pc.ground_z_estimate,
    )


__all__ = ["crop_to_vrf"]
