"""3D U-Net backbone for the aerial branch (placeholder — 3DHDNet §IV-A).

3 down blocks (3, 5, 5 layers; 64/128/256 channels) + 3 up blocks back to original resolution.
3D convolutions throughout — preserves vertical-stack discrimination (the whole point of 3DHDNet
vs 2D-bottleneck approaches like PointPillars / VoxelNet).

Implementation deferred — see [README.md](README.md).
"""
from __future__ import annotations

import torch
from torch import nn


class AerialBackbone3D(nn.Module):
    def __init__(self) -> None:
        super().__init__()

    def forward(self, voxel_features: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        raise NotImplementedError(
            "AerialBackbone3D.forward is not implemented yet. See branches/aerial/README.md."
        )


__all__ = ["AerialBackbone3D"]
