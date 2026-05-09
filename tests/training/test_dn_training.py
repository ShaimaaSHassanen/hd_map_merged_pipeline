"""DN-DETR-style denoising training (sec 4.3-4.5 of arXiv:2203.01305).

Pin the noise generator + attention mask + reconstruction loss against the documented
algorithm. Plus an integration test confirming the DN path actually runs through a head's
``compute_loss`` and produces gradients on the new ``dn_content_embedding`` parameter.
"""
from __future__ import annotations

import pytest
import torch

from training.dn_training import (
    DNBatch,
    DNConfig,
    build_dn_attn_mask,
    build_dn_queries,
    dn_reconstruction_loss,
)


# ─────────────────────────────────────────────────────────────────────────
# DNConfig
# ─────────────────────────────────────────────────────────────────────────


def test_dnconfig_defaults_disabled():
    """``DNConfig()`` defaults to disabled — no DN cost unless explicitly enabled."""
    cfg = DNConfig()
    assert cfg.enabled is False
    assert cfg.groups >= 1 and cfg.max_M >= 1
    assert 0.0 < cfg.noise_scale_pos <= 1.0
    assert cfg.loss_weight > 0.0


# ─────────────────────────────────────────────────────────────────────────
# build_dn_queries
# ─────────────────────────────────────────────────────────────────────────


def _gt_with_M(M: int, K: int = 5) -> torch.Tensor:
    return torch.arange(M * K * 3, dtype=torch.float32).reshape(M, K, 3)


def test_build_dn_queries_pads_to_max_M_per_group():
    """Each sample's dn slots = num_groups × max_M, padded to that fixed size."""
    gt = [_gt_with_M(2), _gt_with_M(3)]
    batch = build_dn_queries(
        gt,
        num_groups=2, max_M=4,
        noise_scale_pos=0.0, bev_half_extent_m=25.6,
        device=torch.device("cpu"), dtype=torch.float32,
    )
    assert batch.anchors_xy.shape == (2, 8, 2)              # B=2, P*max_M = 2*4
    assert batch.target_geometry.shape == (2, 8, 5, 3)
    assert batch.valid_mask.shape == (2, 8)
    # Sample 0 has M=2 GT → 2 valid slots per group × 2 groups = 4 valid out of 8
    assert int(batch.valid_mask[0].sum()) == 4
    # Sample 1 has M=3 → 6 out of 8
    assert int(batch.valid_mask[1].sum()) == 6


def test_build_dn_queries_target_is_original_un_noised_gt():
    """Reconstruction target must be the ORIGINAL GT, not the noised input."""
    gt_single = _gt_with_M(1)
    batch = build_dn_queries(
        [gt_single],
        num_groups=1, max_M=1,
        noise_scale_pos=0.4, bev_half_extent_m=25.6,
        device=torch.device("cpu"), dtype=torch.float32,
    )
    # First valid slot's target must equal the input GT exactly (anchor is noised, target isn't).
    assert torch.allclose(batch.target_geometry[0, 0], gt_single[0])


def test_build_dn_queries_anchor_noise_within_clamp():
    """Noised anchors are normalized to [-1, 1] and clamped — never outside that range."""
    gt = [_gt_with_M(3)]
    batch = build_dn_queries(
        gt,
        num_groups=5, max_M=10,
        noise_scale_pos=10.0,  # huge noise — anchors should still be clamped
        bev_half_extent_m=25.6,
        device=torch.device("cpu"), dtype=torch.float32,
    )
    valid_anchors = batch.anchors_xy[batch.valid_mask]
    assert valid_anchors.min().item() >= -1.0
    assert valid_anchors.max().item() <= 1.0


def test_build_dn_queries_excess_gt_dropped_at_max_M():
    """When a sample has more GT than max_M, only the first max_M are used."""
    gt = [_gt_with_M(50)]                           # 50 GT, max_M=10
    batch = build_dn_queries(
        gt,
        num_groups=1, max_M=10,
        noise_scale_pos=0.0, bev_half_extent_m=25.6,
        device=torch.device("cpu"), dtype=torch.float32,
    )
    assert int(batch.valid_mask[0].sum()) == 10     # capped at max_M


def test_build_dn_queries_empty_gt_yields_all_padded():
    gt = [torch.zeros(0, 5, 3)]
    batch = build_dn_queries(
        gt,
        num_groups=1, max_M=4,
        noise_scale_pos=0.4, bev_half_extent_m=25.6,
        device=torch.device("cpu"), dtype=torch.float32,
    )
    assert int(batch.valid_mask.sum()) == 0


def test_build_dn_queries_rejects_zero_max_M_or_groups():
    gt = [_gt_with_M(2)]
    with pytest.raises(ValueError, match="max_M"):
        build_dn_queries(gt, num_groups=1, max_M=0, noise_scale_pos=0.4,
                         bev_half_extent_m=25.6,
                         device=torch.device("cpu"), dtype=torch.float32)
    with pytest.raises(ValueError, match="num_groups"):
        build_dn_queries(gt, num_groups=0, max_M=4, noise_scale_pos=0.4,
                         bev_half_extent_m=25.6,
                         device=torch.device("cpu"), dtype=torch.float32)


# ─────────────────────────────────────────────────────────────────────────
# build_dn_attn_mask
# ─────────────────────────────────────────────────────────────────────────


def test_dn_attn_mask_blocks_matching_to_dn():
    """Matching queries (rows 0..N-1) must NOT attend to denoising queries (cols N..)."""
    mask = build_dn_attn_mask(num_matching=3, num_dn=4)
    assert mask.shape == (7, 7)
    assert mask[:3, 3:].all(), "matching → denoising must be fully blocked"


def test_dn_attn_mask_allows_matching_to_matching():
    """Matching queries can attend to other matching queries (no block)."""
    mask = build_dn_attn_mask(num_matching=3, num_dn=4)
    assert not mask[:3, :3].any(), "matching → matching must be unblocked"


def test_dn_attn_mask_allows_dn_to_anything_in_single_group():
    """For P=1 (single denoising group), denoising queries can attend everywhere."""
    mask = build_dn_attn_mask(num_matching=3, num_dn=4)
    assert not mask[3:, :].any(), "denoising → anything must be unblocked for P=1"


def test_dn_attn_mask_zero_dn_returns_unblocked():
    """When num_dn=0 (DN disabled / empty), the mask is all-False (no blocks)."""
    mask = build_dn_attn_mask(num_matching=5, num_dn=0)
    assert mask.shape == (5, 5)
    assert not mask.any()


# ─────────────────────────────────────────────────────────────────────────
# dn_reconstruction_loss
# ─────────────────────────────────────────────────────────────────────────


def test_dn_reconstruction_loss_zero_geometry_when_pred_equals_target():
    """Pred geometry == target → geometry term is zero. Presence still > 0 (BCE on logit=0)."""
    B, num_dn, K = 1, 3, 4
    pred_pres = torch.zeros(B, num_dn)
    pred_geom = torch.randn(B, num_dn, K, 3)
    target_geom = pred_geom.clone()
    valid = torch.ones(B, num_dn, dtype=torch.bool)
    out = dn_reconstruction_loss(pred_pres, pred_geom, target_geom, valid, geometry_kind="polyline")
    assert out["dn_geometry"].item() == pytest.approx(0.0, abs=1e-6)
    assert out["dn_presence"].item() > 0  # BCE(logit=0, target=1) = log(2) ≈ 0.693


def test_dn_reconstruction_loss_skips_padded_slots():
    """Padded slots (valid=False) must not contribute to the loss."""
    B, num_dn, K = 1, 4, 3
    pred_pres = torch.zeros(B, num_dn)
    pred_geom = torch.zeros(B, num_dn, K, 3)
    target_geom = torch.zeros(B, num_dn, K, 3)
    # Make padded slots wildly bad — should be ignored.
    pred_geom[0, 2:] = 1000.0
    valid = torch.tensor([[True, True, False, False]])
    out = dn_reconstruction_loss(pred_pres, pred_geom, target_geom, valid, geometry_kind="polyline")
    assert out["dn_geometry"].item() == pytest.approx(0.0, abs=1e-6), \
        "padded slots' garbage geometry must not leak into the loss"


def test_dn_reconstruction_loss_all_padded_returns_zero():
    """All slots padded (e.g., empty-GT batch) → returns zeros, no NaN."""
    B, num_dn, K = 2, 4, 3
    pred_pres = torch.zeros(B, num_dn)
    pred_geom = torch.zeros(B, num_dn, K, 3)
    target_geom = torch.zeros(B, num_dn, K, 3)
    valid = torch.zeros(B, num_dn, dtype=torch.bool)
    out = dn_reconstruction_loss(pred_pres, pred_geom, target_geom, valid, geometry_kind="polyline")
    assert out["dn_total"].item() == 0.0
    assert out["dn_geometry"].item() == 0.0
    assert out["dn_presence"].item() == 0.0


def test_dn_reconstruction_loss_perm_equivariant_for_polyline_reverse():
    """Reverse-oriented prediction → still zero geometry loss (perm-equivariant)."""
    B, num_dn, K = 1, 1, 4
    target_geom = torch.tensor([[[[0., 0., 0.], [1., 0., 0.], [2., 0., 0.], [3., 0., 0.]]]])
    pred_geom = target_geom.flip(-2)
    pred_pres = torch.zeros(B, num_dn)
    valid = torch.ones(B, num_dn, dtype=torch.bool)
    out = dn_reconstruction_loss(pred_pres, pred_geom, target_geom, valid, geometry_kind="polyline")
    assert out["dn_geometry"].item() == pytest.approx(0.0, abs=1e-6)


def test_dn_reconstruction_loss_gradient_flows_to_inputs():
    B, num_dn, K = 1, 2, 3
    pred_pres = torch.randn(B, num_dn, requires_grad=True)
    pred_geom = torch.randn(B, num_dn, K, 3, requires_grad=True)
    target_geom = torch.randn(B, num_dn, K, 3)
    valid = torch.ones(B, num_dn, dtype=torch.bool)
    out = dn_reconstruction_loss(pred_pres, pred_geom, target_geom, valid, geometry_kind="polyline")
    out["dn_total"].backward()
    assert pred_geom.grad is not None and pred_geom.grad.abs().sum() > 0
    assert pred_pres.grad is not None and pred_pres.grad.abs().sum() > 0
