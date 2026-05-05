"""3D aerial branch — operates on the sparse voxel grid to detect aerial elements.

Skeleton only: ``forward`` and ``compute_loss`` raise ``NotImplementedError``. The trainer plumbs
through end-to-end with `--dry-run`. See [README.md](README.md) for the implementation plan.
"""
from __future__ import annotations

from pathlib import Path

import torch

from branches.aerial.backbone import AerialBackbone3D
from branches.aerial.encoder import VoxelFeatureEncoder
from branches.base import Branch
from core.element import MapElement
from core.registry import register_branch, registry
from data.sample import Sample


@register_branch("aerial_3d")
class AerialBranch(Branch):
    name = "aerial_3d"

    def __init__(self, enabled_heads: list[str]) -> None:
        super().__init__(enabled_heads=enabled_heads)
        self.encoder = VoxelFeatureEncoder()
        self.backbone = AerialBackbone3D()
        for head_name in enabled_heads:
            HeadCls = registry.get_head(f"{self.name}:{head_name}")
            self.register_head(HeadCls())

    def forward(self, sample: Sample) -> list[MapElement]:
        raise NotImplementedError(
            "AerialBranch.forward is not implemented yet. See branches/aerial/README.md for the plan."
        )

    def compute_loss(self, sample: Sample) -> dict[str, torch.Tensor]:
        if not sample.has_gt:
            raise ValueError("compute_loss requires sample.gt_elements (training mode)")
        raise NotImplementedError(
            "AerialBranch.compute_loss is not implemented yet. See branches/aerial/README.md."
        )

    def load_weights(self, ckpt_dir: Path) -> None:
        ckpt_dir = Path(ckpt_dir)
        for head_name, head in self.heads.items():
            ckpt = ckpt_dir / self.name / f"{head_name}.pt"
            if not ckpt.exists():
                continue
            head.load_state_dict(torch.load(ckpt, map_location="cpu"))


__all__ = ["AerialBranch"]
