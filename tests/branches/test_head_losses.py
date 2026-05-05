"""Sanity tests for the shared ground-branch losses.

Each loss must be:
1. finite,
2. non-negative (BCE, Dice, masked-BCE all are),
3. lower when the prediction is closer to the target than when it's far from the target.

The losses live in ``training.losses``; the ground branch's heads call them through
``branches/ground/branch.py::compute_loss_batch``.
"""
import torch

from training.losses import dice_bce_loss, masked_per_class_bce


def _seed():
    torch.manual_seed(0)


def _binary_target(b: int = 1, h: int = 16, w: int = 16) -> torch.Tensor:
    """A small binary target with a positive square in the middle."""
    target = torch.zeros((b, 1, h, w))
    target[:, :, h // 4 : 3 * h // 4, w // 4 : 3 * w // 4] = 1.0
    return target


def _logits_for(target: torch.Tensor, scale: float) -> torch.Tensor:
    """Logits in {-scale, +scale} matching the target. Larger ``scale`` → closer-to-perfect."""
    return (target * 2 - 1) * scale


def test_dice_bce_loss_is_finite_nonneg_and_decreases_as_pred_approaches_target():
    """Used by curbs + marking_line_detector + marking_polygon_detector via training/losses.py."""
    _seed()
    target = _binary_target()
    far = _logits_for(target, scale=0.0)  # all-zero logits → uninformative
    close = _logits_for(target, scale=4.0)  # strongly correct logits

    loss_far = dice_bce_loss(far, target)
    loss_close = dice_bce_loss(close, target)

    assert torch.isfinite(loss_far) and torch.isfinite(loss_close)
    assert loss_far.item() >= 0.0
    assert loss_close.item() >= 0.0
    assert loss_close.item() < loss_far.item()


def test_masked_per_class_bce_is_finite_nonneg_and_masked_to_detector_positives():
    """Per-class masked BCE: only counts loss inside detector-positive pixels.

    With the same per-class targets but pred_close vs pred_far, loss must decrease.
    Loss with a no-positive detector-mask should round to 0 (denom clamp safe).
    """
    _seed()
    detector_target = _binary_target().squeeze(1)  # (B, H, W) — what the masked-BCE expects
    cls_target_solid = detector_target.clone()       # all-positives inside the detector region
    cls_target_dashed = torch.zeros_like(detector_target)

    per_class_targets = {"solid": cls_target_solid, "dashed": cls_target_dashed}

    # Far prediction: zero logits everywhere.
    far_logits = {
        "solid": torch.zeros((1, 1, 16, 16)),
        "dashed": torch.zeros((1, 1, 16, 16)),
    }
    # Close prediction: strongly correct on solid, strongly correct on dashed (=negative everywhere).
    close_logits = {
        "solid": (cls_target_solid.unsqueeze(1) * 2 - 1) * 4.0,
        "dashed": (cls_target_dashed.unsqueeze(1) * 2 - 1) * 4.0,
    }

    loss_far = masked_per_class_bce(far_logits, per_class_targets, detector_target)
    loss_close = masked_per_class_bce(close_logits, per_class_targets, detector_target)

    assert torch.isfinite(loss_far) and torch.isfinite(loss_close)
    assert loss_far.item() >= 0.0
    assert loss_close.item() >= 0.0
    assert loss_close.item() < loss_far.item()

    # With a fully-zero detector target, the masked loss is gated to zero (the denom clamp
    # prevents NaN / inf).
    zero_detector = torch.zeros_like(detector_target)
    loss_zero_detector = masked_per_class_bce(close_logits, per_class_targets, zero_detector)
    assert torch.isfinite(loss_zero_detector)
    assert loss_zero_detector.item() == 0.0
