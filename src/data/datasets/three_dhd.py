"""3DHD CityScenes dataset adapter — training/dev mode with full GT HD map.

The pose source is ``Dataset/<split>.json``. Per-sample assembly (tile loading, crop, BEV,
voxelize) is inherited from ``BaseDataset``; this adapter adds the GT-attachment step on top.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from core.element import MapElement, SourceInfo
from core.registry import register_dataset
from data.datasets.base import BaseDataset, DatasetConfig, filter_pose_spacing
from data.sample import Sample
from core.geometry import BBox2D
from loaders import hd_map, split_index
from loaders.taxonomies.three_dhd import THREE_DHD_TAXONOMY

Split3DHD = Literal["train", "val", "test"]


@dataclass
class ThreeDHDConfig(DatasetConfig):
    split: Split3DHD = "train"


@register_dataset("three_dhd")
class ThreeDHDDataset(BaseDataset):
    config: ThreeDHDConfig

    def __init__(self, config: ThreeDHDConfig) -> None:
        self.config = config
        self._init_shared()
        self._hd_map = hd_map.HDMap.from_directory(
            config.root / "HD_Map", taxonomy=THREE_DHD_TAXONOMY
        )
        self._poses = filter_pose_spacing(
            split_index.read_split(config.root, config.split),
            config.pose_min_spacing_m,
        )

    def __len__(self) -> int:
        return len(self._poses)

    def __getitem__(self, index: int) -> Sample:
        pose = self._poses[index]
        sample = self._build_sample(pose, extra_meta={"split": self.config.split})

        bbox = BBox2D(
            x_min=pose.x_utm + self.config.crop.x_min,
            y_min=pose.y_utm + self.config.crop.y_min,
            x_max=pose.x_utm + self.config.crop.x_max,
            y_max=pose.y_utm + self.config.crop.y_max,
        ).expand(margin=5.0)
        gt_in_region = self._hd_map.read_in_region(bbox)
        sample.gt_elements = [_attach_source(e, pose.key) for e in gt_in_region]
        return sample


def _attach_source(el: MapElement, sample_key: str) -> MapElement:
    """Stamp every GT element with branch=gt provenance for traceability."""
    return MapElement(
        element_type=el.element_type,
        geometry=el.geometry,
        attributes=dict(el.attributes),
        confidence=1.0,
        descriptor=el.descriptor,
        source=SourceInfo(branch="gt", head="gt", sample_id=sample_key),
        element_id=el.element_id,
    )


__all__ = ["Split3DHD", "ThreeDHDConfig", "ThreeDHDDataset"]
