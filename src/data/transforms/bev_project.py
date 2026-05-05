"""On-the-fly 2.5D BEV projection — ``PointCloud`` (VRF) → ``(1024, 1024, 3) uint8``.

THMA spec: top-down parallel projection, 0.05 m / pixel, 1024×1024 image (51.2 m square FOV
centered on the ego vehicle). Channels are R = reflection intensity, G = max-z elevation,
B = min-z elevation. Each channel is independently normalized to 0-255.

Caller is expected to pass a cloud already cropped to ego frame and z-normalized over ground
(see ``crop.py`` and ``normalize.py``). For raw UTM clouds the result is meaningless.
"""
from __future__ import annotations

import numpy as np

from data.point_cloud import PointCloud
from loaders.bev_image import BEV_HALF_EXTENT_M, BEV_RESOLUTION_M, BEV_SIZE_PX


def project_to_bev(pc: PointCloud) -> np.ndarray:
    """Project a VRF point cloud to a 3-channel BEV image.

    Pixel (0, 0) is at VRF ``(x=+HALF_EXTENT, y=+HALF_EXTENT)`` so that "forward" is up in image
    coordinates and "left" is to the image's left — matches the THMA convention (rotate-to-heading
    is implicit because the input is already in VRF).
    """
    if pc.frame != "vrf":
        raise ValueError("project_to_bev requires a VRF point cloud (apply crop_to_vrf first)")

    xy_mask = (
        (pc.x >= -BEV_HALF_EXTENT_M)
        & (pc.x < BEV_HALF_EXTENT_M)
        & (pc.y >= -BEV_HALF_EXTENT_M)
        & (pc.y < BEV_HALF_EXTENT_M)
    )

    img = np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.float32)
    if not xy_mask.any():
        return img.astype(np.uint8)

    x = pc.x[xy_mask]
    y = pc.y[xy_mask]
    z = pc.z[xy_mask]
    intensity = pc.intensity[xy_mask]

    # x forward → image row 0 = max +x (forward = up); y left → image col 0 = max +y (left = left).
    row = ((BEV_HALF_EXTENT_M - x) / BEV_RESOLUTION_M).astype(np.int32)
    col = ((BEV_HALF_EXTENT_M - y) / BEV_RESOLUTION_M).astype(np.int32)
    np.clip(row, 0, BEV_SIZE_PX - 1, out=row)
    np.clip(col, 0, BEV_SIZE_PX - 1, out=col)

    flat_idx = row * BEV_SIZE_PX + col

    # Channel 0: max intensity per pixel
    intensity_flat = np.zeros(BEV_SIZE_PX * BEV_SIZE_PX, dtype=np.float32)
    np.maximum.at(intensity_flat, flat_idx, intensity)

    # Channel 1: max z; channel 2: min z. Initialize with sentinels so np.{maximum,minimum}.at works.
    max_z_flat = np.full(BEV_SIZE_PX * BEV_SIZE_PX, -np.inf, dtype=np.float32)
    min_z_flat = np.full(BEV_SIZE_PX * BEV_SIZE_PX, +np.inf, dtype=np.float32)
    np.maximum.at(max_z_flat, flat_idx, z)
    np.minimum.at(min_z_flat, flat_idx, z)

    occupied = intensity_flat > 0
    img[..., 0] = (intensity_flat * 255.0).reshape(BEV_SIZE_PX, BEV_SIZE_PX)

    z_max = max_z_flat.copy()
    z_min = min_z_flat.copy()
    z_max[~occupied] = 0.0
    z_min[~occupied] = 0.0
    if occupied.any():
        z_max_norm = _normalize_to_byte(z_max, occupied)
        z_min_norm = _normalize_to_byte(z_min, occupied)
        img[..., 1] = z_max_norm.reshape(BEV_SIZE_PX, BEV_SIZE_PX)
        img[..., 2] = z_min_norm.reshape(BEV_SIZE_PX, BEV_SIZE_PX)

    return np.clip(img, 0, 255).astype(np.uint8)


def _normalize_to_byte(values: np.ndarray, occupied: np.ndarray) -> np.ndarray:
    out = np.zeros_like(values, dtype=np.float32)
    if not occupied.any():
        return out
    v = values[occupied]
    v_min, v_max = float(v.min()), float(v.max())
    if v_max <= v_min:
        out[occupied] = 0.0
    else:
        out[occupied] = (v - v_min) / (v_max - v_min) * 255.0
    return out


__all__ = ["project_to_bev"]
