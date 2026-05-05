"""3DHD CityScenes dataset adapter — training/dev mode with full GT HD map."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np

from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import BBox2D, CropExtent3D, Point3D, Polygon3D, Polyline3D
from core.registry import register_dataset
from data.datasets.base import BaseDataset, DatasetConfig
from data.point_cloud import PointCloud
from data.sample import Sample
from data.transforms.crop import crop_to_vrf
from data.transforms.normalize import normalize_z_over_ground
from data.transforms.voxelize import voxelize
from loaders import bev_image, hd_map, pointcloud_tile, split_index, tile_index
from loaders.pointcloud_tile import BinTileSpec
from loaders.split_index import Split

Split3DHD = Literal["train", "val", "test"]


@dataclass
class ThreeDHDConfig(DatasetConfig):
    split: Split3DHD = "train"
    enable_voxelization: bool = True
    enable_bev: bool = True
    # 3DHD defaults: UTM32N, scale 1000, offsets 500_000 / 5_000_000.
    crs: str = "EPSG:32632"


@register_dataset("three_dhd")
class ThreeDHDDataset(BaseDataset):
    config: ThreeDHDConfig

    def __init__(self, config: ThreeDHDConfig) -> None:
        self.config = config
        self._tile_index = tile_index.TileIndex.from_metadata(config.root / "HD_Map_MetaData")
        self._hd_map = hd_map.HDMap.from_directory(config.root / "HD_Map")
        self._poses = _filter_pose_spacing(
            split_index.read_split(config.root, config.split),
            config.pose_min_spacing_m,
        )
        self._tile_cache: dict[str, dict[str, np.ndarray]] = {}
        self._bin_spec = BinTileSpec(
            scale=config.bin_scale,
            offset_x=config.bin_offset_x,
            offset_y=config.bin_offset_y,
            offset_z=config.bin_offset_z,
            crs=config.crs,
        )

    def __len__(self) -> int:
        return len(self._poses)

    def __getitem__(self, index: int) -> Sample:
        pose = self._poses[index]
        x_utm, y_utm = pose.x_utm, pose.y_utm

        pc_utm = self._load_point_cloud_around(x_utm, y_utm)
        pc_vrf = crop_to_vrf(pc_utm, x_utm, y_utm, pose.yaw_deg, extent=self.config.crop)
        pc_vrf = normalize_z_over_ground(
            pc_vrf, extent_z_after=(self.config.crop.z_min, self.config.crop.z_max)
        )

        bev = bev_image.load(pose, self.config.root, point_cloud=pc_vrf) if self.config.enable_bev else _empty_bev()
        voxel_grid = (
            voxelize(pc_vrf, voxel_size_m=self.config.voxel_size_m, extent=self.config.crop, max_points_per_voxel=self.config.max_points_per_voxel)
            if self.config.enable_voxelization
            else None
        )

        bbox = BBox2D(
            x_min=x_utm + self.config.crop.x_min,
            y_min=y_utm + self.config.crop.y_min,
            x_max=x_utm + self.config.crop.x_max,
            y_max=y_utm + self.config.crop.y_max,
        ).expand(margin=5.0)
        gt_in_region = self._hd_map.read_in_region(bbox)
        gt_elements = [_attach_source(e, pose.key) for e in gt_in_region]

        return Sample(
            sample_pose=pose,
            point_cloud=pc_vrf,
            voxel_grid=voxel_grid,
            bev_image=bev,
            gt_elements=gt_elements,
            meta={"crs": self.config.crs, "split": self.config.split},
        )

    def _load_point_cloud_around(self, x_utm: float, y_utm: float) -> PointCloud:
        radius = max(abs(self.config.crop.x_min), abs(self.config.crop.x_max), abs(self.config.crop.y_min), abs(self.config.crop.y_max)) * 1.5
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


def _filter_pose_spacing(poses, min_spacing_m: float):
    if min_spacing_m <= 0 or not poses:
        return list(poses)
    kept = [poses[0]]
    last_x, last_y = poses[0].x_utm, poses[0].y_utm
    for p in poses[1:]:
        if (p.x_utm - last_x) ** 2 + (p.y_utm - last_y) ** 2 >= min_spacing_m**2:
            kept.append(p)
            last_x, last_y = p.x_utm, p.y_utm
    return kept


def _attach_source(el: MapElement, sample_key: str) -> MapElement:
    src = SourceInfo(branch="gt", head="gt", sample_id=sample_key)
    return MapElement(
        element_type=el.element_type,
        geometry=el.geometry,
        attributes=dict(el.attributes),
        confidence=1.0,
        descriptor=el.descriptor,
        source=src,
        element_id=el.element_id,
    )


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


__all__ = ["Split3DHD", "ThreeDHDConfig", "ThreeDHDDataset"]
