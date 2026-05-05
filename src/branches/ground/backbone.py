"""SegFormer backbone for the 2.5D ground branch (placeholder).

Implementation deferred — see [README.md](README.md). When implemented, this should provide a
hierarchical feature pyramid that all heads share, with separate hooks for the MAE
self-supervised pre-training stage and the weakly-supervised fine-tuning stage.
"""
from __future__ import annotations

import torch
from torch import nn


class SegFormerBackbone(nn.Module):
    """Placeholder for the SegFormer encoder + lightweight MLP decoder.

    Expected (post-implementation) interface:
    - input: BEV tensor ``(B, 3, H, W)`` float in [0, 1]
    - output: feature pyramid ``list[Tensor]`` at multiple resolutions, OR a single fused feature map
      depending on the head's preferences (TBD).
    """

    def __init__(self, variant: str = "MiT-B2") -> None:
        super().__init__()
        self.variant = variant

    def forward(self, bev: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        raise NotImplementedError(
            "SegFormerBackbone.forward is not implemented yet. See branches/ground/README.md."
        )


__all__ = ["SegFormerBackbone"]
