"""Base dataset abstractions.

A dataset is anything that yields ``Sample`` objects. ``ThreeDHDDataset`` (training/eval) and
``ProductionDataset`` (inference) are the two reference implementations; new sources just
subclass ``BaseDataset`` and register via ``@register_dataset``.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import torch.utils.data

from core.geometry import CropExtent3D
from data.sample import Sample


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


class BaseDataset(torch.utils.data.Dataset, ABC):
    """Abstract base for all dataset adapters in the pipeline.

    Subclasses must implement ``__len__`` and ``__getitem__``; the latter must return a fully
    populated ``Sample``. ``gt_elements`` is ``None`` for inference-only sources.
    """

    config: DatasetConfig

    @abstractmethod
    def __len__(self) -> int: ...

    @abstractmethod
    def __getitem__(self, index: int) -> Sample: ...

    def __iter__(self) -> Iterator[Sample]:
        for i in range(len(self)):
            yield self[i]


__all__ = ["BaseDataset", "DatasetConfig"]
