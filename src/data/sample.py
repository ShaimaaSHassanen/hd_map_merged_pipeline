"""``Sample`` — the unified per-frame data record consumed by both branches.

A ``Sample`` is dataset-agnostic: ``ThreeDHDDataset`` and ``ProductionDataset`` both emit this same
shape. The only difference is whether ``gt_elements`` is populated (training) or ``None``
(inference). Branches/fusion/router/export must never branch on dataset type — they only check
``gt_elements is None`` when they need GT (e.g. loss computation).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from core.element import MapElement
from data.point_cloud import PointCloud
from loaders.split_index import SamplePose


@dataclass
class VoxelGrid:
    """Sparse voxel representation for the 3D branch's encoder.

    Cubic voxels by default (40 cm — see 3DHDNet §IV-A). The 2.5D branch ignores this field.
    """

    occupied_indices: np.ndarray  # int32 (M, 3) — voxel index in (i, j, k)
    points_per_voxel: np.ndarray  # int32 (M,)   — count per occupied voxel
    point_features: np.ndarray  # float32 (M, K_max, F) — padded per-voxel point features
    voxel_size_m: float = 0.4
    grid_extent_vrf: tuple[float, float, float, float, float, float] = (-10.0, 50.8, -20.0, 20.0, -2.0, 7.6)

    def __len__(self) -> int:
        return int(self.occupied_indices.shape[0])


@dataclass
class Sample:
    sample_pose: SamplePose
    point_cloud: PointCloud
    voxel_grid: VoxelGrid | None
    bev_image: np.ndarray  # (1024, 1024, 3) uint8
    gt_elements: list[MapElement] | None = None  # None in production / inference mode
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def has_gt(self) -> bool:
        return self.gt_elements is not None

    @property
    def key(self) -> str:
        return self.sample_pose.key

    def require_gt(self, *, where: str) -> list[MapElement]:
        """Return ``self.gt_elements``, raising a uniform ``ValueError`` if the sample is
        inference-only.

        Used by every supervised path that needs GT — replaces the otherwise-duplicated
        ``if not sample.has_gt: raise ValueError("...")`` guard scattered across heads,
        branches, and target builders.
        """
        if self.gt_elements is None:
            raise ValueError(f"{where} requires sample.gt_elements (training mode)")
        return self.gt_elements

    def has_field(self, name: str) -> bool:
        """Return ``True`` when ``name`` is populated with real data (not an empty fallback).

        ``BaseDataset._build_sample`` always emits every Sample field, but fills disabled ones
        with empty sentinels (zero BEV, zero-point ``PointCloud``, ``voxel_grid=None``). This
        helper is the contract used by ``Branch.requires`` validation — branches declare which
        fields they read, and the trainer checks ``sample.has_field(field)`` before training
        starts to refuse silent empty-data runs.
        """
        if name == "bev_image":
            return self.bev_image is not None and bool(self.bev_image.any())
        if name == "voxel_grid":
            return self.voxel_grid is not None
        if name == "point_cloud":
            return len(self.point_cloud.x) > 0
        if name == "gt_elements":
            return self.gt_elements is not None
        if name == "sample_pose":
            return self.sample_pose is not None
        raise ValueError(f"Sample.has_field: unknown field name {name!r}")


__all__ = ["Sample", "VoxelGrid"]
