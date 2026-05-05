"""Cubic voxelization for the 3D branch's encoder.

Inspired by 3DHDNet §IV-A. The encoder downstream consumes a sparse occupied-voxel list with a
padded per-voxel point feature tensor — we produce that here without any ML framework dependency
(numpy only).
"""
from __future__ import annotations

import numpy as np

from core.geometry import CropExtent3D
from data.point_cloud import PointCloud
from data.sample import VoxelGrid


def voxelize(
    pc: PointCloud,
    voxel_size_m: float = 0.4,
    extent: CropExtent3D = CropExtent3D(),
    max_points_per_voxel: int = 100,
) -> VoxelGrid:
    """Bin VRF points into a uniform 3D grid.

    Returns a ``VoxelGrid`` with:
    - ``occupied_indices``: ``(M, 3)`` int32 — index of each occupied voxel in (i, j, k).
    - ``points_per_voxel``: ``(M,)`` int32 — count per voxel (capped at ``max_points_per_voxel``).
    - ``point_features``: ``(M, K_max, F)`` float32 — per-point ``(x, y, z, intensity)`` padded with
      zeros up to ``K_max = max_points_per_voxel``.
    """
    if pc.frame != "vrf":
        raise ValueError("voxelize requires a VRF point cloud")

    n_x = int(round((extent.x_max - extent.x_min) / voxel_size_m))
    n_y = int(round((extent.y_max - extent.y_min) / voxel_size_m))
    n_z = int(round((extent.z_max - extent.z_min) / voxel_size_m))

    in_range = (
        (pc.x >= extent.x_min)
        & (pc.x < extent.x_max)
        & (pc.y >= extent.y_min)
        & (pc.y < extent.y_max)
        & (pc.z >= extent.z_min)
        & (pc.z < extent.z_max)
    )
    if not in_range.any():
        return VoxelGrid(
            occupied_indices=np.zeros((0, 3), dtype=np.int32),
            points_per_voxel=np.zeros((0,), dtype=np.int32),
            point_features=np.zeros((0, max_points_per_voxel, 4), dtype=np.float32),
            voxel_size_m=voxel_size_m,
            grid_extent_vrf=extent.as_tuple(),
        )

    x = pc.x[in_range]
    y = pc.y[in_range]
    z = pc.z[in_range]
    i = pc.intensity[in_range]

    ix = np.clip(((x - extent.x_min) / voxel_size_m).astype(np.int32), 0, n_x - 1)
    iy = np.clip(((y - extent.y_min) / voxel_size_m).astype(np.int32), 0, n_y - 1)
    iz = np.clip(((z - extent.z_min) / voxel_size_m).astype(np.int32), 0, n_z - 1)
    flat = ix * (n_y * n_z) + iy * n_z + iz

    order = np.argsort(flat, kind="stable")
    flat = flat[order]
    x, y, z, i = x[order], y[order], z[order], i[order]
    ix, iy, iz = ix[order], iy[order], iz[order]

    unique_flat, starts = np.unique(flat, return_index=True)
    counts = np.diff(np.append(starts, len(flat)))
    counts_capped = np.minimum(counts, max_points_per_voxel)

    m = len(unique_flat)
    occupied = np.stack([ix[starts], iy[starts], iz[starts]], axis=1).astype(np.int32)
    features = np.zeros((m, max_points_per_voxel, 4), dtype=np.float32)
    for k, (s, c) in enumerate(zip(starts, counts_capped)):
        features[k, :c, 0] = x[s : s + c]
        features[k, :c, 1] = y[s : s + c]
        features[k, :c, 2] = z[s : s + c]
        features[k, :c, 3] = i[s : s + c]

    return VoxelGrid(
        occupied_indices=occupied,
        points_per_voxel=counts_capped.astype(np.int32),
        point_features=features,
        voxel_size_m=voxel_size_m,
        grid_extent_vrf=extent.as_tuple(),
    )


__all__ = ["voxelize"]
