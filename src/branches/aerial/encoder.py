"""Voxel feature encoder for the 3D aerial branch (placeholder — 3DHDNet §IV-A inspired).

Two-stage 2D-conv encoder that turns a sparse occupied-voxel grid with per-voxel point features
into a dense 3D feature volume. Output channels default to 256.

Implementation deferred — see [README.md](README.md).
"""
from __future__ import annotations

import torch
from torch import nn


class VoxelFeatureEncoder(nn.Module):
    def __init__(self, in_channels: int = 4, hidden: int = 128, out_channels: int = 256) -> None:
        super().__init__()
        self.in_channels = in_channels
        self.hidden = hidden
        self.out_channels = out_channels

    def forward(self, voxel_features: torch.Tensor, occupied_indices: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        raise NotImplementedError(
            "VoxelFeatureEncoder.forward is not implemented yet. See branches/aerial/README.md."
        )


__all__ = ["VoxelFeatureEncoder"]
