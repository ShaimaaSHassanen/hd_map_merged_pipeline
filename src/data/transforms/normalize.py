"""Z-normalization vs estimated ground level."""
from __future__ import annotations

import numpy as np

from data.point_cloud import PointCloud


def normalize_z_over_ground(pc: PointCloud, extent_z_after: tuple[float, float] | None = None) -> PointCloud:
    """Subtract the mean z of ground-classified points from all points.

    If no ground points are present, falls back to the median z (robust to outliers). The
    ``ground_z_estimate`` is stored on the returned cloud so the BEV projector can recover the
    original geodetic height. Optionally crops z to ``extent_z_after`` after normalization.
    """
    if pc.is_ground.any():
        ground_z = float(np.mean(pc.z[pc.is_ground]))
    else:
        ground_z = float(np.median(pc.z)) if pc.z.size else 0.0

    z = pc.z - ground_z
    new_pc = PointCloud(
        x=pc.x,
        y=pc.y,
        z=z,
        intensity=pc.intensity,
        is_ground=pc.is_ground,
        frame=pc.frame,
        crs=pc.crs,
        ground_z_estimate=ground_z,
    )
    if extent_z_after is not None:
        z_min, z_max = extent_z_after
        mask = (z >= z_min) & (z <= z_max)
        new_pc = new_pc.filter(mask)
    return new_pc


__all__ = ["normalize_z_over_ground"]
