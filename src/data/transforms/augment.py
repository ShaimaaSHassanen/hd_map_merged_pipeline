"""Training-time augmentations — random translation + yaw rotation. Stubs for now."""
from __future__ import annotations

import numpy as np

from data.point_cloud import PointCloud


def random_translate(pc: PointCloud, sigma_m: float = 1.0, rng: np.random.Generator | None = None) -> PointCloud:
    rng = rng or np.random.default_rng()
    if sigma_m <= 0:
        return pc
    dx, dy = rng.normal(0.0, sigma_m, size=2)
    return pc.with_xyz(pc.x + dx, pc.y + dy, pc.z)


def random_yaw(pc: PointCloud, max_deg: float = 20.0, rng: np.random.Generator | None = None) -> PointCloud:
    rng = rng or np.random.default_rng()
    if max_deg <= 0:
        return pc
    yaw = np.deg2rad(rng.uniform(-max_deg, max_deg))
    c, s = np.cos(yaw), np.sin(yaw)
    return pc.with_xyz(c * pc.x - s * pc.y, s * pc.x + c * pc.y, pc.z)


__all__ = ["random_translate", "random_yaw"]
