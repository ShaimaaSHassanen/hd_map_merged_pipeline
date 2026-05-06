"""2.5D ground branch — operates on the BEV image to detect ground elements.

Wires the SegFormer backbone + 5 heads (curbs + line/polygon detectors + line/polygon
classifiers). ``forward_features`` runs the BEV → tensor → crop → backbone path (single
sample or batched); the inherited ``Branch.forward`` dispatches that feature map to every
registered head. ``forward_batch`` is the legacy raw-logit batched path used by
``compute_loss_batch``; PR-4 will replace its callsite with the feature-centric trainer
dispatch.
"""
from __future__ import annotations

import inspect
from typing import Any

import torch

from branches.base import Branch
from branches.ground.backbone import SegFormerBackbone
from branches.ground.targets import build_road_topology_targets_batch, build_targets_batch
from core.registry import register_branch, registry
from data.collate import bev_to_tensor, module_device
from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX
from training.losses import dice_bce_loss, masked_heading_cosine_loss, masked_per_class_bce


# Translation from the legacy ``enabled_heads`` config name (kept for back-compat with
# ``configs/training/train_ground.yaml``) to the new top-level ``head:<element_type>:<class>``
# registry key. PR-3c retires this table once configs migrate to the new keys directly.
_LEGACY_HEAD_NAME_TO_NEW_KEY: dict[str, str] = {
    "curbs": "head:curb",
    "marking_line_detector": "head:marking_line:detector",
    "marking_line_classifier": "head:marking_line:classifier",
    "marking_polygon_detector": "head:marking_polygon:detector",
    "marking_polygon_classifier": "head:marking_polygon:classifier",
    "road_topology": "head:road_topology",
}


@register_branch("ground_2_5d")
class GroundBranch(Branch):
    name = "ground_2_5d"
    modality = "ground"
    requires = ["bev_image"]

    def __init__(
        self,
        enabled_heads: list[str],
        backbone_variant: str = "MiT-B2",
        bev_crop_size_px: int = BEV_SIZE_PX,
        head_kwargs: dict[str, dict] | None = None,
        backbone_pretrained: bool = True,
    ) -> None:
        super().__init__(enabled_heads=enabled_heads)
        self.backbone = SegFormerBackbone(variant=backbone_variant, pretrained=backbone_pretrained)
        self.bev_crop_size_px = int(bev_crop_size_px)
        if self.bev_crop_size_px > BEV_SIZE_PX or self.bev_crop_size_px <= 0:
            raise ValueError(
                f"bev_crop_size_px must be in (0, {BEV_SIZE_PX}]; got {bev_crop_size_px}"
            )
        head_kwargs = head_kwargs or {}
        for head_name in enabled_heads:
            try:
                head_key = _LEGACY_HEAD_NAME_TO_NEW_KEY[head_name]
            except KeyError as e:
                raise KeyError(
                    f"unknown ground-branch head {head_name!r}; valid: "
                    f"{sorted(_LEGACY_HEAD_NAME_TO_NEW_KEY)}"
                ) from e
            HeadCls = registry.get_head(head_key)
            kwargs = dict(head_kwargs.get(head_name, {}))
            sig = inspect.signature(HeadCls.__init__)
            if "in_channels" in sig.parameters and "in_channels" not in kwargs:
                kwargs["in_channels"] = self.backbone.out_channels
            self.register_head(HeadCls(**kwargs))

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

        Returns ``(B, C, S, S)``. Used by the Phase 1 trainer dispatch (one backbone forward
        per batch, then per-head loss/inference calls fan out from the same features). Today
        ``compute_loss_batch`` still uses ``forward_batch`` for raw logits — that's the PR-4
        seam.
        """
        bev = torch.cat([bev_to_tensor(s.bev_image, device=module_device(self)) for s in samples], dim=0)
        bev = self._center_crop_bev(bev)
        return self.backbone(bev)

    def forward_batch(self, bev_batch: torch.Tensor) -> dict[str, Any]:
        """Run the backbone + all enabled heads on a batched BEV tensor ``(B, 3, H, W)``.

        Center-crops to ``self.bev_crop_size_px`` first (no-op if already at target size, so
        callers that pre-cropped — e.g. ``compute_loss_batch`` — pay nothing). Output spatial
        size is therefore always ``bev_crop_size_px × bev_crop_size_px``.

        Returns a dict of raw head outputs:
        - ``curbs``: ``(B, 1, S, S)`` logits where ``S = bev_crop_size_px`` (if curbs head enabled)
        - ``marking_line_detector``: ``(B, 1, S, S)`` logits
        - ``marking_line_classifier``: ``{class: (B, 1, S, S) logits}``
        - ``marking_polygon_detector``: ``(B, 1, S, S)`` logits
        - ``marking_polygon_classifier``: ``{class: (B, 1, S, S) logits}``
        - ``road_topology``: ``(B, 3, S, S)`` (affinity + heading-sin + heading-cos)
        """
        bev_batch = self._center_crop_bev(bev_batch)
        features = self.backbone(bev_batch)
        out: dict[str, Any] = {}
        for head_name, head in self.heads.items():
            out[head_name] = head(features)
        return out

    def compute_loss_batch(self, samples: list[Sample], device: torch.device | None = None) -> dict[str, torch.Tensor]:
        """Per-head supervised loss on a batch of ``Sample``s. Returns ``{head_name: scalar}``."""
        if not samples:
            raise ValueError("compute_loss_batch requires a non-empty samples list")
        for s in samples:
            s.require_gt(where="GroundBranch.compute_loss_batch")

        device = device or module_device(self)
        bev = torch.cat([bev_to_tensor(s.bev_image, device=device) for s in samples], dim=0)
        # ``forward_batch`` crops internally; no explicit crop here.

        # Pull the classifier classes from the registered heads (so adding a class only requires
        # updating the head's `classes` list and re-registering).
        line_classes = list(getattr(self.heads["marking_line_classifier"], "classes", [])) if "marking_line_classifier" in self.heads else []
        poly_classes = list(getattr(self.heads["marking_polygon_classifier"], "classes", [])) if "marking_polygon_classifier" in self.heads else []

        targets = build_targets_batch(samples, line_classes, poly_classes, image_size=self.bev_crop_size_px)
        targets = {
            k: (v.to(device) if isinstance(v, torch.Tensor) else {ck: cv.to(device) for ck, cv in v.items()})
            for k, v in targets.items()
        }

        outputs = self.forward_batch(bev)

        losses: dict[str, torch.Tensor] = {}
        if "curbs" in outputs:
            losses["curbs"] = dice_bce_loss(outputs["curbs"], targets["curbs"].unsqueeze(1))

        if "marking_line_detector" in outputs:
            losses["marking_line_detector"] = dice_bce_loss(
                outputs["marking_line_detector"], targets["marking_line"].unsqueeze(1)
            )
        if "marking_line_classifier" in outputs:
            losses["marking_line_classifier"] = masked_per_class_bce(
                outputs["marking_line_classifier"],
                targets["marking_line_classes"],
                targets["marking_line"],
            )

        if "marking_polygon_detector" in outputs:
            losses["marking_polygon_detector"] = dice_bce_loss(
                outputs["marking_polygon_detector"], targets["marking_polygon"].unsqueeze(1)
            )
        if "marking_polygon_classifier" in outputs:
            losses["marking_polygon_classifier"] = masked_per_class_bce(
                outputs["marking_polygon_classifier"],
                targets["marking_polygon_classes"],
                targets["marking_polygon"],
            )

        if "road_topology" in outputs:
            topo_targets = build_road_topology_targets_batch(samples, image_size=self.bev_crop_size_px)
            topo_targets = {k: v.to(device) for k, v in topo_targets.items()}
            topo_logits = outputs["road_topology"]
            affinity_loss = dice_bce_loss(
                topo_logits[:, 0:1], topo_targets["road_affinity"].unsqueeze(1)
            )
            heading_loss = masked_heading_cosine_loss(
                sin_pred=topo_logits[:, 1],
                cos_pred=topo_logits[:, 2],
                sin_target=topo_targets["heading_sin"],
                cos_target=topo_targets["heading_cos"],
                mask=topo_targets["heading_mask"],
            )
            losses["road_topology"] = affinity_loss + heading_loss

        return losses

    def compute_loss(self, sample: Sample) -> dict[str, torch.Tensor]:
        return self.compute_loss_batch([sample])


__all__ = ["GroundBranch"]
