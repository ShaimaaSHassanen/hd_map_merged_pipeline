"""Point cloud container — a thin wrapper around numpy arrays with the canonical field set.

Created by ``io.pointcloud_tile.read_tile`` (after dict assembly) or by transforms (after crop /
normalize). The ``frame`` field tracks whether the points are still in their source planar CRS
(typically UTM) or have been rotated/translated into the ego vehicle reference frame (VRF).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Literal

import numpy as np

PCFrame = Literal["utm", "vrf"]


@dataclass
class PointCloud:
    x: np.ndarray  # float64 (N,)
    y: np.ndarray  # float64 (N,)
    z: np.ndarray  # float64 (N,)
    intensity: np.ndarray  # float32 (N,) in [0, 1]
    is_ground: np.ndarray  # bool    (N,)
    frame: PCFrame = "utm"
    crs: str = "EPSG:32632"  # informational metadata for the planar frame; ignored once frame=='vrf'
    ground_z_estimate: float | None = None  # mean z of ground points (set by normalize)

    def __post_init__(self) -> None:
        n = self.x.shape[0]
        for name in ("y", "z", "intensity", "is_ground"):
            arr = getattr(self, name)
            if arr.shape[0] != n:
                raise ValueError(f"PointCloud field '{name}' has length {arr.shape[0]}; expected {n}")

    def __len__(self) -> int:
        return int(self.x.shape[0])

    @property
    def xyz(self) -> np.ndarray:
        return np.stack([self.x, self.y, self.z], axis=1)

    def filter(self, mask: np.ndarray) -> PointCloud:
        return replace(
            self,
            x=self.x[mask],
            y=self.y[mask],
            z=self.z[mask],
            intensity=self.intensity[mask],
            is_ground=self.is_ground[mask],
        )

    def with_xyz(self, x: np.ndarray, y: np.ndarray, z: np.ndarray, frame: PCFrame | None = None) -> PointCloud:
        return replace(self, x=x, y=y, z=z, frame=frame or self.frame)


__all__ = ["PCFrame", "PointCloud"]
