"""Unified single-class-per-pixel segmentation head — the YOLO-style fallback.

End-to-end ground model: HuggingFace `SegformerForSemanticSegmentation` (encoder + MLP
decoder + final 1×1 conv mapped to all ground-element classes) bundled into one
`nn.Module`. One state_dict, one `.pt` file (~5M params for MiT-B0 backbone).

When this head is enabled in `configs/branches/ground.yaml`'s `enabled_heads`, the
trainer saves *only* `heads/bev_unified_seg.pt`. The branch's standalone backbone is
unused at inference (the head owns its own SegFormer encoder); the per-shape
`PolylineDecoder` / `PolygonDecoder` are also not used (post-processing is deterministic).

Per-class kind dispatch (polyline vs polygon vs lane-with-topology) lives in
`CLASS_TO_KIND`; it drives which post-processing primitive (`skeletonize_to_polylines`
vs `contour_to_polygons`) runs on each output channel.

The lane-topology relation extraction is **left as TODO for Stage 2** of this fallback's
implementation — currently lanes are emitted as plain polylines without
``RELATION``-typed connecting edges. Existing `road_topology._pair_endpoints` will be
adapted to consume the predicted lane polylines once Stage 2 lands.

See `docs/plans/segmentation_fallback.md` for the full plan + decision criteria.
"""
from __future__ import annotations

import logging
from typing import Iterator

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from branches.base import QueryHead

log = logging.getLogger(__name__)
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from core.vrf import vrf_to_utm
from data.sample import Sample
from heads._constants import GROUND_MODALITY
from heads._seg_postprocess import (
    contour_to_polygons,
    pixel_polyline_to_vrf,
    skeletonize_to_polylines,
)


# Per-class post-processing kind. Drives which primitive runs on each output channel
# at inference time.
CLASS_TO_KIND: dict[str, str] = {
    # Curbs (polyline). Names match the 3DHD taxonomy — the loader passes ``cls`` from
    # ``Curbs.json`` (``high_curb``/``low_curb``) straight through to ``attributes.kind``,
    # so the head's class names must match exactly or the rasterization silently drops
    # every GT curb and the metric buckets predictions and GT under different keys.
    "high_curb": "polyline",
    "low_curb": "polyline",
    # Line markings (polyline)
    "solid": "polyline",
    "dashed": "polyline",
    "stop_line": "polyline",
    # Lane centerlines (polyline; topology relations derived in Stage 2)
    "lane": "polyline",
    # Polygon markings
    "pedestrian_crossing": "polygon",
    "chevron": "polygon",
    "arrow_left": "polygon",
    "arrow_straight": "polygon",
    "arrow_right": "polygon",
    "arrow_straight_left": "polygon",
    "arrow_straight_right": "polygon",
    "arrow_deflection_left": "polygon",
    "arrow_deflection_right": "polygon",
    "arrow_left_right": "polygon",
    "bicycle_crossing": "polygon",
}

# Per-kind ElementType for the emitted MapElement.
_KIND_TO_ELEMENT_TYPE: dict[str, ElementType] = {
    "high_curb": ElementType.CURB,
    "low_curb": ElementType.CURB,
    "solid": ElementType.MARKING_LINE,
    "dashed": ElementType.MARKING_LINE,
    "stop_line": ElementType.MARKING_LINE,
    "lane": ElementType.LANE,
    "pedestrian_crossing": ElementType.MARKING_POLYGON,
    "chevron": ElementType.MARKING_POLYGON,
    "arrow_left": ElementType.MARKING_POLYGON,
    "arrow_straight": ElementType.MARKING_POLYGON,
    "arrow_right": ElementType.MARKING_POLYGON,
    "arrow_straight_left": ElementType.MARKING_POLYGON,
    "arrow_straight_right": ElementType.MARKING_POLYGON,
    "arrow_deflection_left": ElementType.MARKING_POLYGON,
    "arrow_deflection_right": ElementType.MARKING_POLYGON,
    "arrow_left_right": ElementType.MARKING_POLYGON,
    "bicycle_crossing": ElementType.MARKING_POLYGON,
}


def _focal_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    *,
    gamma: float = 2.0,
    alpha: float = 0.25,
) -> torch.Tensor:
    """Per-pixel binary focal loss (Lin et al. 2017) for multi-class one-hot targets.

    ``logits`` and ``targets`` share shape ``(B, C, H, W)``. ``alpha`` weights the
    positive class (foreground); ``gamma`` down-weights easy examples. Returns a scalar
    loss reduced via mean.
    """
    bce = F.binary_cross_entropy_with_logits(logits, targets, reduction="none")
    p = torch.sigmoid(logits)
    p_t = p * targets + (1 - p) * (1 - targets)
    alpha_t = alpha * targets + (1 - alpha) * (1 - targets)
    return (alpha_t * (1 - p_t) ** gamma * bce).mean()


def _dice_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    *,
    eps: float = 1e-6,
) -> torch.Tensor:
    """Soft Dice loss over ``(B, C, H, W)``. Sums over spatial + batch dims, mean over classes.

    Complements focal loss on heavy class imbalance — focal handles per-pixel imbalance,
    Dice handles per-class total-area imbalance (rare classes' loss contribution scales
    with their pixel count, not their image count).
    """
    probs = torch.sigmoid(logits)
    intersection = (probs * targets).sum(dim=(0, 2, 3))
    cardinalities = probs.sum(dim=(0, 2, 3)) + targets.sum(dim=(0, 2, 3))
    dice_per_class = (2 * intersection + eps) / (cardinalities + eps)
    return (1 - dice_per_class).mean()


# Registered after :func:`_focal_loss` and :func:`_dice_loss` so the import-time decoration
# resolves cleanly.
from core.registry import register_head  # noqa: E402


@register_head("head:bev_unified_seg")
class UnifiedSegHead(QueryHead):
    """End-to-end SegFormer-based unified-class segmentation head.

    Owns the entire ground pipeline (encoder + decoder + per-class output) as one
    HuggingFace `SegformerForSemanticSegmentation` model. Per-class post-processing
    extracts `MapElement`s from the multi-class softmax output. Loss is focal + Dice on
    one-hot rasterized GT.
    """

    name = "bev_unified_seg"
    output_element_types = (
        ElementType.CURB,
        ElementType.MARKING_LINE,
        ElementType.MARKING_POLYGON,
        ElementType.LANE,
    )
    attend_to: list[str] = [GROUND_MODALITY]
    # Head owns its own SegFormer encoder and never reads from ``features_per_branch``.
    # Setting this False lets the trainer / runner skip the ground branch's backbone
    # forward when this is the only enabled head — eliminates a redundant ~50% of
    # per-step compute in the unified-seg-only configuration.
    requires_branch_features: bool = False

    classes: list[str] = list(CLASS_TO_KIND.keys())

    def __init__(
        self,
        *,
        backbone_variant: str = "MiT-B0",
        focal_alpha: float = 0.25,
        focal_gamma: float = 2.0,
        dice_weight: float = 0.5,
        confidence_threshold: float = 0.5,
        min_polyline_length_px: int = 5,
        min_polygon_area_px: int = 20,
        simplify_tolerance_px: float = 1.0,
    ) -> None:
        from transformers import SegformerForSemanticSegmentation

        super().__init__()
        # End-to-end SegFormer: encoder + lightweight MLP decoder + final 1×1 conv to
        # `len(classes)` output channels. ``ignore_mismatched_sizes=True`` lets us swap the
        # final conv layer (HF's pretrained checkpoint has a different num_labels).
        hf_id = f"nvidia/{backbone_variant.lower()}"  # e.g. "mit-b0" → "nvidia/mit-b0"
        self.model = SegformerForSemanticSegmentation.from_pretrained(
            hf_id,
            num_labels=len(self.classes),
            ignore_mismatched_sizes=True,
        )
        self.focal_alpha = float(focal_alpha)
        self.focal_gamma = float(focal_gamma)
        self.dice_weight = float(dice_weight)
        self.confidence_threshold = float(confidence_threshold)
        self.min_polyline_length_px = int(min_polyline_length_px)
        self.min_polygon_area_px = int(min_polygon_area_px)
        self.simplify_tolerance_px = float(simplify_tolerance_px)

    # ─── nn.Module + checkpoint plumbing ─────────────────────────────────────

    def named_subcomponents(self) -> Iterator[tuple[str, nn.Module]]:
        """Single-file checkpoint: yields nothing → trainer saves the whole head as one ``.pt``.

        Per-class fine-tuning support (slice the final 1×1 conv per class) is deferred to
        Stage 4 of the fallback plan; until then this head behaves as a single trainable
        unit.
        """
        return iter(())

    # ─── Loss path ───────────────────────────────────────────────────────────

    def compute_loss(
        self,
        features_per_branch: dict[str, torch.Tensor],
        samples: list[Sample],
    ) -> torch.Tensor:
        """Multi-class focal + Dice loss on the rasterized one-hot GT.

        Ignores ``features_per_branch`` — this head owns its own encoder. The trainer
        still passes the dict for contract symmetry with `QueryHead`.
        """
        self._require_gt_batch(samples)
        bev = self._stack_bev(samples).to(self._model_device())
        logits = self.model(pixel_values=bev).logits  # (B, num_classes, H, W)
        # SegFormer's decoder outputs at 1/4 input resolution; upsample to match GT raster.
        if logits.shape[-2:] != bev.shape[-2:]:
            logits = F.interpolate(logits, size=bev.shape[-2:], mode="bilinear", align_corners=False)
        targets = self._rasterize_multiclass_gt(samples).to(logits.device).to(logits.dtype)
        focal = _focal_loss(logits, targets, alpha=self.focal_alpha, gamma=self.focal_gamma)
        dice = _dice_loss(logits, targets)
        return focal + self.dice_weight * dice

    # ─── Inference path ─────────────────────────────────────────────────────

    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        bev = self._stack_bev([sample]).to(self._model_device())
        with torch.no_grad():
            logits = self.model(pixel_values=bev).logits
            if logits.shape[-2:] != bev.shape[-2:]:
                logits = F.interpolate(logits, size=bev.shape[-2:], mode="bilinear", align_corners=False)
            masks = torch.sigmoid(logits)[0].cpu().numpy()  # (num_classes, H, W)
        elements: list[MapElement] = []
        source = SourceInfo(branch="", head=self.name, sample_id=sample.key)
        pose = sample.sample_pose
        for cls_idx, cls_name in enumerate(self.classes):
            mask = masks[cls_idx] > self.confidence_threshold
            if mask.sum() == 0:
                continue
            kind = CLASS_TO_KIND[cls_name]
            element_type = _KIND_TO_ELEMENT_TYPE[cls_name]
            confidence = float(masks[cls_idx][mask].mean())
            if kind == "polyline":
                for pixel_polyline in skeletonize_to_polylines(
                    mask.astype(np.uint8),
                    min_length_px=self.min_polyline_length_px,
                    simplify_tolerance_px=self.simplify_tolerance_px,
                ):
                    vrf_xyz = pixel_polyline_to_vrf(pixel_polyline)
                    utm_xyz = vrf_to_utm(vrf_xyz, pose.x_utm, pose.y_utm, pose.yaw_deg)
                    elements.append(MapElement(
                        element_type=element_type,
                        geometry=Polyline3D(points=utm_xyz),
                        attributes={"kind": cls_name},
                        confidence=confidence,
                        source=source,
                    ))
            else:  # polygon
                for pixel_polygon in contour_to_polygons(
                    mask.astype(np.uint8),
                    min_area_px=self.min_polygon_area_px,
                    simplify_tolerance_px=self.simplify_tolerance_px,
                ):
                    vrf_xyz = pixel_polyline_to_vrf(pixel_polygon)
                    utm_xyz = vrf_to_utm(vrf_xyz, pose.x_utm, pose.y_utm, pose.yaw_deg)
                    elements.append(MapElement(
                        element_type=element_type,
                        geometry=Polygon3D(points=utm_xyz),
                        attributes={"kind": cls_name},
                        confidence=confidence,
                        source=source,
                    ))
        # TODO (Stage 2): derive RELATION elements from the predicted "lane" polylines via
        # the existing `road_topology._pair_endpoints` logic.
        return elements

    def _warn_unknown_kind_once(self, kind: str) -> None:
        """Log once per unrecognised GT ``kind`` so silent rasterization-skips are visible.

        A GT element whose ``kind`` isn't in ``CLASS_TO_KIND`` contributes zero supervision
        — the head's corresponding output channel never sees a positive label and stays at
        random init. Pre-fix this happened invisibly (curbs were spelled ``high_curb`` on
        disk but ``curb_high`` in the head's class list, so every curb was skipped); post-
        fix the warning surfaces any future drift between dataset taxonomy and head
        nomenclature on the very first val pass.
        """
        seen = getattr(self, "_warned_kinds", None)
        if seen is None:
            seen = set()
            self._warned_kinds = seen
        if kind in seen:
            return
        seen.add(kind)
        log.warning(
            "UnifiedSegHead: GT kind %r is not in CLASS_TO_KIND — these elements contribute "
            "no supervision and will read F1=0 in the per-class metric. Known classes: %s",
            kind, sorted(self.classes),
        )

    # ─── GT rasterization ───────────────────────────────────────────────────

    def _rasterize_multiclass_gt(self, samples: list[Sample]) -> torch.Tensor:
        """Rasterize each sample's GT elements into a one-hot ``(B, num_classes, H, W)`` mask.

        For each GT element with a recognized ``kind``: project UTM → VRF → BEV pixel,
        then `cv2.polylines` (line kinds) or `cv2.fillPoly` (polygon kinds) draws the
        element into the appropriate channel. Elements outside the BEV crop are clipped.
        Returns a CPU float tensor.
        """
        import cv2

        from core.vrf import utm_to_vrf
        from loaders.bev_image import BEV_SIZE_PX, vrf_to_pixel

        B = len(samples)
        targets = np.zeros((B, len(self.classes), BEV_SIZE_PX, BEV_SIZE_PX), dtype=np.float32)
        class_to_idx = {name: i for i, name in enumerate(self.classes)}
        for b, sample in enumerate(samples):
            pose = sample.sample_pose
            for el in sample.gt_elements or []:
                # Aerial-only element types (TRAFFIC_SIGN, POLE, …) are not this head's
                # responsibility — silently skip without warning. The warning is reserved
                # for ground-element kinds the head is *supposed* to predict but can't
                # (typically a dataset/head taxonomy drift, e.g. the curb_high vs
                # high_curb mismatch this guard was originally added for).
                if el.element_type not in self.output_element_types:
                    continue
                kind = (el.attributes or {}).get("kind") or el.element_type.value
                if kind not in class_to_idx:
                    self._warn_unknown_kind_once(kind)
                    continue
                cls_idx = class_to_idx[kind]
                pts_utm = el.geometry.points
                if pts_utm.shape[0] == 0:
                    continue
                pts_vrf = utm_to_vrf(pts_utm, pose.x_utm, pose.y_utm, pose.yaw_deg)
                pts_px = vrf_to_pixel(pts_vrf[:, :2]).astype(np.int32)
                if isinstance(el.geometry, Polyline3D):
                    cv2.polylines(targets[b, cls_idx], [pts_px.reshape(-1, 1, 2)], False, 1.0, thickness=2)
                elif isinstance(el.geometry, Polygon3D):
                    cv2.fillPoly(targets[b, cls_idx], [pts_px.reshape(-1, 1, 2)], 1.0)
        return torch.from_numpy(targets)

    # ─── Helpers ────────────────────────────────────────────────────────────

    def _stack_bev(self, samples: list[Sample]) -> torch.Tensor:
        """Stack ``(H, W, 3)`` uint8 BEVs into ``(B, 3, H, W)`` float [0, 1] tensor."""
        bevs = np.stack([s.bev_image for s in samples])  # (B, H, W, 3)
        bev_tensor = torch.from_numpy(bevs).permute(0, 3, 1, 2).float() / 255.0
        return bev_tensor

    def _model_device(self) -> torch.device:
        return next(self.model.parameters()).device


__all__ = ["CLASS_TO_KIND", "UnifiedSegHead"]
