"""Production dataset adapter — PC binaries + BEV PNGs only, no GT HD map.

Output is a fully generated HD map; this dataset feeds inference, not training.

Coordinate-system note: ``crs`` defaults to ``EPSG:32639`` (UTM39N, Qatar). The ``.bin`` format
is intrinsically planar — lat/lon → UTM projection should happen at capture time so the binary
tiles are already metric. If you need in-pipeline projection, write a custom adapter that
constructs a ``loaders.coords.CRSConverter`` explicitly.

Per-sample assembly is inherited from ``BaseDataset``. This adapter only differs in its pose
source (``samples.json`` instead of ``Dataset/<split>.json``) and in *not* attaching GT —
``Sample.gt_elements`` stays ``None``.
"""
from __future__ import annotations

from dataclasses import dataclass

from core.registry import register_dataset
from data.datasets.base import BaseDataset, DatasetConfig
from data.sample import Sample
from loaders import split_index


@dataclass
class ProductionConfig(DatasetConfig):
    crs: str = "EPSG:32639"  # Qatar UTM39N default; override per deployment


@register_dataset("production")
class ProductionDataset(BaseDataset):
    config: ProductionConfig

    def __init__(self, config: ProductionConfig) -> None:
        self.config = config
        self._init_shared()
        self._poses = split_index.read_production_samples(config.root)

    def __len__(self) -> int:
        return len(self._poses)

    def __getitem__(self, index: int) -> Sample:
        return self._build_sample(self._poses[index])


__all__ = ["ProductionConfig", "ProductionDataset"]
