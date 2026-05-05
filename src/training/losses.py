"""Shared loss building blocks used by both branch trainers and individual heads."""
from __future__ import annotations

import torch
from torch import nn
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


__all__ = ["dice_loss", "focal_loss", "smooth_l1"]
