"""Base dataset abstractions.

A dataset is anything that yields ``Sample`` objects. ``ThreeDHDDataset`` (training/eval) and
``ProductionDataset`` (inference) are the two reference implementations; new sources just
subclass ``BaseDataset`` and register via ``@register_dataset``.

The bulk of the per-sample work (tile loading, crop-to-VRF, normalize, BEV, voxelize) is
shared across all reference adapters and lives on ``BaseDataset`` itself. Subclasses provide
the *pose source* (which split JSON to read) and any source-specific extras (e.g. GT
attachment for the 3DHD adapter).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import numpy as np
import torch.utils.data

from core.geometry import CropExtent3D
from data.point_cloud import PointCloud
from data.sample import Sample, VoxelGrid
from data.transforms.crop import crop_to_vrf
from data.transforms.normalize import normalize_z_over_ground
from data.transforms.voxelize import voxelize
from loaders import bev_image, pointcloud_tile, tile_index
from loaders.pointcloud_tile import BinTileSpec
from loaders.split_index import SamplePose


@dataclass
class DatasetConfig:
    """Common config consumed by both reference datasets.

    Source-specific extras (e.g. ``split`` for 3DHD) live as subclasses' own dataclass fields.
    """

    root: Path
    crs: str = "EPSG:32632"  # CRS the dataset returns and the pipeline operates in
    crop: CropExtent3D = field(default_factory=CropExtent3D)
    voxel_size_m: float = 0.4
    max_points_per_voxel: int = 100
    pose_min_spacing_m: float = 2.0  # 3DHDNet §III-C — dedup poses below this distance
    bin_scale: float = 1000.0
    bin_offset_x: float = 500_000.0
    bin_offset_y: float = 5_000_000.0
    bin_offset_z: float = 0.0
    enable_voxelization: bool = True
    enable_bev: bool = True
    # When False, ``_build_sample`` skips reading the point-cloud tiles for this sample
    # entirely — ``Sample.point_cloud`` becomes an empty PointCloud and ``Sample.voxel_grid``
    # becomes None. Use this when training a branch that only consumes BEV (the ground branch
    # with pre-rendered PNGs); each tile is ~100 MB, so loading them per-sample for an
    # otherwise-ignored field is a fast path to OOM. Requires ``enable_voxelization=False``
    # (the voxelizer requires a populated PointCloud) AND a pre-rendered BEV PNG to exist
    # for every sample (no on-the-fly projection fallback).
    enable_point_cloud: bool = True
    # Max number of unique tile arrays held in ``_tile_cache``. Tiles average ~100 MB so the
    # default 24 caps the cache at ~2.4 GB. Once exceeded, oldest tiles are evicted (LRU).
    # Set to None for unbounded caching (the legacy behavior — easy to OOM on a real run).
    tile_cache_size: int | None = 24


class BaseDataset(torch.utils.data.Dataset, ABC):
    """Abstract base for all dataset adapters.

    Subclasses must implement ``__len__`` and ``__getitem__``. The default ``__getitem__``
    template is ``_build_sample(pose)`` — call it from your subclass to assemble the
    ``Sample``, then attach any extras (e.g. GT elements) before returning.
    """

    config: DatasetConfig
    _poses: list[SamplePose]
    _tile_index: tile_index.TileIndex
    _tile_cache: OrderedDict[str, dict[str, np.ndarray]]
    _bin_spec: BinTileSpec

    def _init_shared(self) -> None:
        """Set up the shared infrastructure subclasses depend on (tile index, bin spec, cache).

        Subclasses must populate ``self.config`` before calling this.
        """
        self._tile_index = tile_index.TileIndex.from_metadata(self.config.root / "HD_Map_MetaData")
        self._tile_cache = OrderedDict()
        self._bin_spec = BinTileSpec(
            scale=self.config.bin_scale,
            offset_x=self.config.bin_offset_x,
            offset_y=self.config.bin_offset_y,
            offset_z=self.config.bin_offset_z,
            crs=self.config.crs,
        )

    @abstractmethod
    def __len__(self) -> int: ...

    @abstractmethod
    def __getitem__(self, index: int) -> Sample: ...

    def __iter__(self) -> Iterator[Sample]:
        for i in range(len(self)):
            yield self[i]

    def _build_sample(self, pose: SamplePose, *, extra_meta: dict | None = None) -> Sample:
        """Assemble a ``Sample`` from a pose: load PC tiles → VRF crop → normalize → BEV + voxel.

        Returns the Sample with ``gt_elements=None``. Subclasses that have GT (3DHD) attach it
        after this call.
        """
        x_utm, y_utm = pose.x_utm, pose.y_utm

        if self.config.enable_point_cloud:
            pc_utm = self._load_point_cloud_around(x_utm, y_utm)
            pc_vrf = crop_to_vrf(pc_utm, x_utm, y_utm, pose.yaw_deg, extent=self.config.crop)
            pc_vrf = normalize_z_over_ground(
                pc_vrf, extent_z_after=(self.config.crop.z_min, self.config.crop.z_max)
            )
        else:
            # Caller is opting out of point-cloud loading entirely (typical for ground-only
            # training with pre-rendered BEV PNGs — saves ~100 MB per sample of allocator
            # churn). ``bev_image.load`` won't have a fallback, so a missing PNG raises.
            pc_vrf = _empty_pc(self.config.crs)

        bev = (
            bev_image.load(pose, self.config.root, point_cloud=pc_vrf)
            if self.config.enable_bev
            else _empty_bev()
        )
        voxel_grid: VoxelGrid | None = (
            voxelize(
                pc_vrf,
                voxel_size_m=self.config.voxel_size_m,
                extent=self.config.crop,
                max_points_per_voxel=self.config.max_points_per_voxel,
            )
            if self.config.enable_voxelization
            else None
        )

        meta = {"crs": self.config.crs}
        if extra_meta:
            meta.update(extra_meta)

        return Sample(
            sample_pose=pose,
            point_cloud=pc_vrf,
            voxel_grid=voxel_grid,
            bev_image=bev,
            gt_elements=None,
            meta=meta,
        )

    def _load_point_cloud_around(self, x_utm: float, y_utm: float) -> PointCloud:
        """Read all .bin tiles intersecting a circle around ``(x_utm, y_utm)`` and concatenate."""
        crop = self.config.crop
        radius = max(abs(crop.x_min), abs(crop.x_max), abs(crop.y_min), abs(crop.y_max)) * 1.5
        tiles = self._tile_index.find_tiles_for_pose(x_utm, y_utm, radius=radius)
        if not tiles:
            return _empty_pc(self.config.crs)

        x_parts, y_parts, z_parts, i_parts, g_parts = [], [], [], [], []
        for name in tiles:
            tile_path = self.config.root / "HD_PointCloud_Tiles" / f"{name}.bin"
            if not tile_path.exists():
                continue
            data = self._tile_cache.get(name)
            if data is None:
                data = pointcloud_tile.read_tile(tile_path, spec=self._bin_spec)
                self._tile_cache[name] = data
                # LRU eviction — bound the cache so long runs don't OOM. Each tile is ~100 MB.
                cap = self.config.tile_cache_size
                if cap is not None and len(self._tile_cache) > cap:
                    self._tile_cache.popitem(last=False)
            else:
                # Refresh recency so this tile is now the most-recently-used.
                self._tile_cache.move_to_end(name)
            x_parts.append(data["x"])
            y_parts.append(data["y"])
            z_parts.append(data["z"])
            i_parts.append(data["intensity"])
            g_parts.append(data["is_ground"])

        if not x_parts:
            return _empty_pc(self.config.crs)

        return PointCloud(
            x=np.concatenate(x_parts),
            y=np.concatenate(y_parts),
            z=np.concatenate(z_parts),
            intensity=np.concatenate(i_parts),
            is_ground=np.concatenate(g_parts),
            frame="utm",
            crs=self.config.crs,
        )


def dataset_from_config(cfg: dict) -> BaseDataset:
    """Build a registered dataset from a parsed YAML config dict.

    Single source of truth for the "look up the dataset class by name, introspect its config
    dataclass, instantiate" dance. Used by every script that takes a dataset config + by
    ``pipeline/runner.py``.

    Resolves string annotations introduced by ``from __future__ import annotations`` using
    ``typing.get_type_hints`` so the config dataclass is correctly identified at runtime.
    Promotes a ``crop`` mapping → :class:`CropExtent3D` automatically.
    """
    import typing

    from core.registry import registry

    name = cfg["name"]
    DatasetCls = registry.get_dataset(name)
    hints = typing.get_type_hints(DatasetCls.__init__)
    ConfigCls = hints.get("config")
    if ConfigCls is None:
        raise TypeError(
            f"Dataset {name!r} __init__ has no 'config' annotation. Annotate the parameter "
            "with the concrete config dataclass."
        )

    fields = {k: v for k, v in cfg.items() if k != "name"}
    if "root" in fields:
        fields["root"] = Path(fields["root"])
    if "crop" in fields and isinstance(fields["crop"], dict):
        fields["crop"] = CropExtent3D(**fields["crop"])
    return DatasetCls(ConfigCls(**fields))


def filter_pose_spacing(poses: list[SamplePose], min_spacing_m: float) -> list[SamplePose]:
    """Drop poses closer than ``min_spacing_m`` to the previous kept pose (3DHDNet §III-C)."""
    if min_spacing_m <= 0 or not poses:
        return list(poses)
    kept = [poses[0]]
    last_x, last_y = poses[0].x_utm, poses[0].y_utm
    for p in poses[1:]:
        if (p.x_utm - last_x) ** 2 + (p.y_utm - last_y) ** 2 >= min_spacing_m**2:
            kept.append(p)
            last_x, last_y = p.x_utm, p.y_utm
    return kept


def _empty_bev() -> np.ndarray:
    return np.zeros((bev_image.BEV_SIZE_PX, bev_image.BEV_SIZE_PX, 3), dtype=np.uint8)


def _empty_pc(crs: str) -> PointCloud:
    return PointCloud(
        x=np.zeros(0, dtype=np.float64),
        y=np.zeros(0, dtype=np.float64),
        z=np.zeros(0, dtype=np.float64),
        intensity=np.zeros(0, dtype=np.float32),
        is_ground=np.zeros(0, dtype=bool),
        frame="utm",
        crs=crs,
    )


__all__ = ["BaseDataset", "DatasetConfig", "dataset_from_config", "filter_pose_spacing"]
