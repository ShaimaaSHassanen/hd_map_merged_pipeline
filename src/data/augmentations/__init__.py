"""Data augmentations — train-time-only, GT-aware ``Sample`` → ``Sample`` transforms.

Augmentations subclass :class:`Augmenter` (a thin nn.Module-style ABC). Each transform
takes a ``Sample`` and returns a (possibly modified) ``Sample`` with both the input data
(BEV / voxel grid / camera) and ``gt_elements`` updated in lockstep — flipping the BEV
must also flip the GT polylines, otherwise loss is computed against misaligned targets.

Augmentations are applied at *training* time only via :class:`AugmentedDataset`. The
val / test datasets stay raw — augmentation is a regularizer for the training distribution,
not a property of the data layer itself.

Today the package ships BEV-only transforms. Aerial (voxel) and camera (image)
augmentations are TODO under Phase 1 — see [src/data/README.md](../README.md)'s Roadmap
Tasks.
"""
from data.augmentations.base import Augmenter, build_augmenters_from_config
from data.augmentations.color_jitter import BEVColorJitter
from data.augmentations.random_flip import BEVRandomFlip

__all__ = [
    "Augmenter",
    "BEVColorJitter",
    "BEVRandomFlip",
    "build_augmenters_from_config",
]
