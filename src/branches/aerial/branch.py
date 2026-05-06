"""3D aerial branch — operates on the sparse voxel grid to detect aerial elements.

Skeleton only: ``forward_features`` and ``compute_loss`` raise ``NotImplementedError``. The
trainer plumbs through end-to-end with `--dry-run`. See [README.md](README.md) for the
implementation plan.
"""
from __future__ import annotations

import torch

from branches.aerial.backbone import AerialBackbone3D
from branches.aerial.encoder import VoxelFeatureEncoder
from branches.base import Branch
from core.registry import register_branch, registry
from data.sample import Sample


@register_branch("aerial_3d")
class AerialBranch(Branch):
    name = "aerial_3d"
    modality = "aerial"
    requires = ["voxel_grid"]

    def __init__(self, enabled_heads: list[str] | None = None) -> None:
        super().__init__()
        self.encoder = VoxelFeatureEncoder()
        self.backbone = AerialBackbone3D()
        # Aerial heads are not yet QueryHead-migrated (Phase 4 lands them in ``src/heads/``).
        # ``enabled_heads`` is accepted for back-compat with the legacy YAML schema but
        # ignored — the registry keys haven't been finalized yet.
        if enabled_heads:
            for head_key in enabled_heads:
                HeadCls = registry.get_head(f"{self.name}:{head_key}")
                head = HeadCls()
                self.heads[head.name] = head

    def forward_features(self, sample: Sample) -> torch.Tensor:
        raise NotImplementedError(
            "AerialBranch.forward_features is not implemented yet. See branches/aerial/README.md for the plan."
        )

    def compute_loss(self, sample: Sample) -> dict[str, torch.Tensor]:
        sample.require_gt(where="AerialBranch.compute_loss")
        raise NotImplementedError(
            "AerialBranch.compute_loss is not implemented yet. See branches/aerial/README.md."
        )

__all__ = ["AerialBranch"]
