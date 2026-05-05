"""2.5D ground branch — operates on the BEV image to detect ground elements.

Skeleton only: ``forward`` and ``compute_loss`` raise ``NotImplementedError``. The trainer can
still build the full DataLoader / optimizer plumbing around it (it short-circuits cleanly when
the branch raises). See [README.md](README.md) for the implementation plan.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import torch

from branches.base import Branch, Head
from branches.ground.backbone import SegFormerBackbone
from core.element import MapElement
from core.registry import register_branch, registry
from data.sample import Sample


@register_branch("ground_2_5d")
class GroundBranch(Branch):
    name = "ground_2_5d"

    def __init__(self, enabled_heads: list[str], backbone_variant: str = "MiT-B2") -> None:
        super().__init__(enabled_heads=enabled_heads)
        self.backbone = SegFormerBackbone(variant=backbone_variant)
        for head_name in enabled_heads:
            HeadCls = registry.get_head(f"{self.name}:{head_name}")
            self.register_head(HeadCls())

    def forward(self, sample: Sample) -> list[MapElement]:
        raise NotImplementedError(
            "GroundBranch.forward is not implemented yet. See branches/ground/README.md for the plan."
        )

    def compute_loss(self, sample: Sample) -> dict[str, torch.Tensor]:
        if not sample.has_gt:
            raise ValueError("compute_loss requires sample.gt_elements (training mode)")
        raise NotImplementedError(
            "GroundBranch.compute_loss is not implemented yet. See branches/ground/README.md."
        )

    def load_weights(self, ckpt_dir: Path) -> None:
        ckpt_dir = Path(ckpt_dir)
        for head_name, head in self.heads.items():
            ckpt = ckpt_dir / self.name / f"{head_name}.pt"
            if not ckpt.exists():
                continue
            head.load_state_dict(torch.load(ckpt, map_location="cpu"))


__all__ = ["GroundBranch"]
