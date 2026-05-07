"""3D aerial branch — operates on the sparse voxel grid to detect aerial elements.

Skeleton only: ``forward_features`` raises ``NotImplementedError``. The trainer plumbs
through end-to-end with `--dry-run`. See [README.md](README.md) for the implementation plan.
"""
from __future__ import annotations

import torch

from branches.aerial.backbone import AerialBackbone3D
from branches.aerial.encoder import VoxelFeatureEncoder
from branches.base import Branch
from core.registry import register_branch
from data.sample import Sample


@register_branch("aerial_3d")
class AerialBranch(Branch):
    name = "aerial_3d"
    modality = "aerial"
    requires = ["voxel_grid"]

    def __init__(self) -> None:
        super().__init__()
        self.encoder = VoxelFeatureEncoder()
        self.backbone = AerialBackbone3D()

    def forward_features(self, sample: Sample) -> torch.Tensor:
        raise NotImplementedError(
            "AerialBranch.forward_features is not implemented yet. See branches/aerial/README.md for the plan."
        )

__all__ = ["AerialBranch"]
