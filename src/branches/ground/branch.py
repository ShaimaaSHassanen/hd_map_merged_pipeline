"""2.5D ground branch — pure feature extractor over the BEV image.

Wires the SegFormer backbone. Heads are top-level (``src/heads/``) — the trainer / runner
dispatches features to them via ``QueryHead.compute_loss`` / ``QueryHead.forward_inference``;
this module owns no head state.

``forward_features`` runs the BEV → tensor → crop → backbone path on a single sample;
``forward_features_batch`` is the batched variant the trainer's feature-centric dispatcher
calls once per batch.
"""
from __future__ import annotations

import torch

from branches.base import Branch
from branches.ground.backbone import SegFormerBackbone
from core.registry import register_branch
from data.collate import bev_to_tensor, module_device
from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX


@register_branch("ground_2_5d")
class GroundBranch(Branch):
    name = "ground_2_5d"
    modality = "ground"
    requires = ["bev_image"]

    def __init__(
        self,
        backbone_variant: str = "MiT-B2",
        bev_crop_size_px: int = BEV_SIZE_PX,
        backbone_pretrained: bool = True,
    ) -> None:
        super().__init__()
        self.backbone = SegFormerBackbone(variant=backbone_variant, pretrained=backbone_pretrained)
        self.bev_crop_size_px = int(bev_crop_size_px)
        if self.bev_crop_size_px > BEV_SIZE_PX or self.bev_crop_size_px <= 0:
            raise ValueError(
                f"bev_crop_size_px must be in (0, {BEV_SIZE_PX}]; got {bev_crop_size_px}"
            )

    def _center_crop_bev(self, bev: torch.Tensor) -> torch.Tensor:
        """Center-crop a ``(B, 3, H, W)`` BEV tensor to ``(B, 3, S, S)`` where ``S = bev_crop_size_px``.

        Lenient: when input H or W is smaller than ``S``, the input is returned unchanged
        (no upsampling — callers like smoke tests that intentionally pass a small BEV for
        speed shouldn't have to know about the crop config). Resolution stays at 0.05 m/px;
        when an actual crop happens it narrows the field of view from ±25.6 m to
        ±(``bev_crop_size_px`` × 0.025) m.
        """
        size = self.bev_crop_size_px
        h, w = bev.shape[-2:]
        if h <= size or w <= size:
            return bev  # input already at-or-below target — no crop
        r0 = (h - size) // 2
        c0 = (w - size) // 2
        return bev[:, :, r0 : r0 + size, c0 : c0 + size]

    def forward_features(self, sample: Sample) -> torch.Tensor:
        """Single-sample feature extraction: ``sample.bev_image`` → tensor → crop → backbone.

        Returns the SegFormer-decoded feature map ``(1, C, S, S)`` where ``S = bev_crop_size_px``
        and ``C = self.backbone.out_channels``. Inference dispatch (``self.forward``) and the
        Phase 1 trainer dispatch both consume this tensor.
        """
        bev = bev_to_tensor(sample.bev_image, device=module_device(self))
        bev = self._center_crop_bev(bev)
        return self.backbone(bev)

    def forward_features_batch(self, samples: list[Sample]) -> torch.Tensor:
        """Batched feature extraction: stack each sample's BEV → crop → backbone.

        Returns ``(B, C, S, S)``. The trainer's feature-centric dispatcher calls this once
        per batch, then fans the resulting feature map out to every head's
        ``compute_loss(features_per_branch, samples)``.
        """
        bev = torch.cat([bev_to_tensor(s.bev_image, device=module_device(self)) for s in samples], dim=0)
        bev = self._center_crop_bev(bev)
        return self.backbone(bev)


__all__ = ["GroundBranch"]
