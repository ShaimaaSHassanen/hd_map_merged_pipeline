"""Shared loss building blocks used by both branch trainers and individual heads."""
from __future__ import annotations

import torch
from torch.nn import functional as F


def focal_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    alpha: float = 0.25,
    gamma: float = 2.0,
    reduction: str = "mean",
) -> torch.Tensor:
    """Binary focal loss (Lin et al. 2017)."""
    p = torch.sigmoid(logits)
    ce = F.binary_cross_entropy_with_logits(logits, targets.float(), reduction="none")
    p_t = p * targets + (1 - p) * (1 - targets)
    alpha_t = alpha * targets + (1 - alpha) * (1 - targets)
    loss = alpha_t * (1 - p_t).pow(gamma) * ce
    if reduction == "mean":
        return loss.mean()
    if reduction == "sum":
        return loss.sum()
    return loss


def smooth_l1(pred: torch.Tensor, target: torch.Tensor, beta: float = 1.0, reduction: str = "mean") -> torch.Tensor:
    return F.smooth_l1_loss(pred, target, beta=beta, reduction=reduction)


def dice_loss(
    pred_probs: torch.Tensor,
    target: torch.Tensor,
    smooth: float = 1.0,
    reduction: str = "mean",
) -> torch.Tensor:
    """Soft Dice loss for segmentation. ``pred_probs`` are post-softmax/sigmoid probabilities."""
    intersection = (pred_probs * target).sum(dim=(-2, -1))
    denom = pred_probs.sum(dim=(-2, -1)) + target.sum(dim=(-2, -1))
    dice = (2 * intersection + smooth) / (denom + smooth)
    loss = 1 - dice
    if reduction == "mean":
        return loss.mean()
    if reduction == "sum":
        return loss.sum()
    return loss


def dice_bce_loss(logits: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    """Dice + BCE for binary segmentation. Generic — used by every per-pixel binary detector
    head (curbs, marking_line_detector, marking_polygon_detector, …).
    """
    bce = F.binary_cross_entropy_with_logits(logits, target)
    probs = torch.sigmoid(logits)
    dice = dice_loss(probs, target)
    return bce + dice


def masked_per_class_bce(
    per_class_logits: dict[str, torch.Tensor],
    per_class_targets: dict[str, torch.Tensor],
    gate_target: torch.Tensor,
) -> torch.Tensor:
    """Per-class BCE gated by a binary mask. Generic detect-then-classify loss.

    For every class in ``per_class_logits``, computes ``BCE(logits, target)`` per pixel, then
    multiplies by the gate mask (e.g. the detector's *target* mask, so background pixels don't
    flood the gradient — only pixels where the detector should fire contribute to the
    classifier loss). Returns the mean across classes.

    ``per_class_logits`` and ``per_class_targets`` must have matching keys. Tensor shapes:
    - logits / targets per class: ``(B, 1, H, W)``
    - gate_target: ``(B, H, W)`` (gets unsqueezed internally)

    The gate's ``mask.sum().clamp(min=1.0)`` denominator handles the all-negatives edge case
    (a sample with no positive detector pixels contributes 0 to the loss).
    """
    if not per_class_logits:
        return torch.zeros((), device=gate_target.device, dtype=gate_target.dtype)
    mask = (gate_target > 0.5).float().unsqueeze(1)
    losses = []
    for cls_name, logits in per_class_logits.items():
        target = per_class_targets[cls_name].unsqueeze(1)
        per_pixel = F.binary_cross_entropy_with_logits(logits, target, reduction="none")
        masked = per_pixel * mask
        denom = mask.sum().clamp(min=1.0)
        losses.append(masked.sum() / denom)
    return torch.stack(losses).mean()


def masked_heading_cosine_loss(
    sin_pred: torch.Tensor,
    cos_pred: torch.Tensor,
    sin_target: torch.Tensor,
    cos_target: torch.Tensor,
    mask: torch.Tensor,
) -> torch.Tensor:
    """``1 - cos(predicted_heading - target_heading)``, masked & averaged over positive pixels.

    Pred / target are the raw network channels; both are L2-normalized internally so the loss
    is geometry-correct for any output magnitude. ``mask`` is a binary tensor: only pixels
    where ``mask > 0.5`` contribute. All inputs are ``(B, H, W)`` floats.

    Returns ``zeros(())`` for samples with an empty mask (the topology head's affinity loss
    still trains the road-region channel).
    """
    pred_norm = torch.sqrt(sin_pred**2 + cos_pred**2).clamp(min=1e-6)
    target_norm = torch.sqrt(sin_target**2 + cos_target**2).clamp(min=1e-6)
    cos_diff = (sin_pred * sin_target + cos_pred * cos_target) / (pred_norm * target_norm)
    per_pixel = 1.0 - cos_diff
    m = (mask > 0.5).float()
    denom = m.sum().clamp(min=1.0)
    return (per_pixel * m).sum() / denom


__all__ = [
    "dice_bce_loss",
    "dice_loss",
    "focal_loss",
    "masked_heading_cosine_loss",
    "masked_per_class_bce",
    "smooth_l1",
]
