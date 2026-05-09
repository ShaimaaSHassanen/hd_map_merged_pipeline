"""Permutation-equivariant L1 utilities (MapTR sec 3.3).

Pin the equivalence-class semantics: a polyline is invariant under reversal; a polygon
under cyclic rotation × reflection. The naive L1 loss penalizes the model for predicting
an equivalent re-parametrization; ``min_l1_perm_equivariant`` removes that penalty.
"""
from __future__ import annotations

import pytest
import torch

from training.losses_perm import (
    best_perm_gt,
    best_perm_gt_polygon,
    best_perm_gt_polyline,
    edge_direction_loss,
    min_l1_perm_equivariant,
    min_l1_polygon,
    min_l1_polyline,
    polygon_permutation_indices,
)


# ─────────────────────────────────────────────────────────────────────────
# Polyline: forward / reverse equivalence
# ─────────────────────────────────────────────────────────────────────────


def test_polyline_forward_equals_naive_l1_when_forward_is_better():
    """When the forward orientation has lower L1 than reverse, perm-equiv == naive L1.

    Constructed deterministically: pred and gt aligned forward (gt = pred + small noise),
    so the reverse orientation can't beat forward. Without this construction, random data
    would flip 50/50 between forward and reverse being lower — non-deterministic.
    """
    pred = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0], [3.0, 0.0, 0.0]])
    gt = pred + 0.01  # forward-aligned with tiny offset
    naive = (pred - gt).abs().mean()
    perm = min_l1_polyline(pred, gt)
    # Reverse must be worse: vertex 0 is far from vertex 3, etc.
    reverse_l1 = (pred - gt.flip(0)).abs().mean()
    assert reverse_l1 > naive, "test setup invariant: reverse must be worse here"
    assert torch.allclose(perm, naive)


def test_polyline_reversed_gt_returns_same_loss_as_forward():
    """Reversing the GT polyline must not change the loss — that's the whole point."""
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    forward_loss = min_l1_polyline(pred, gt)
    reverse_loss = min_l1_polyline(pred, gt.flip(0))
    assert torch.allclose(forward_loss, reverse_loss)


def test_polyline_perm_loss_picks_min_of_two_orientations():
    """When pred matches gt-reversed exactly, perm loss is zero (vs naive which would be large)."""
    pred = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0], [3.0, 0.0, 0.0]])
    gt_reversed = pred.flip(0)
    naive = (pred - gt_reversed).abs().mean()
    perm = min_l1_polyline(pred, gt_reversed)
    assert perm.item() == pytest.approx(0.0, abs=1e-6)
    assert naive.item() > 0.5, "naive L1 must penalize the reverse-direction GT"


def test_polyline_broadcasts_on_leading_dims():
    """Inputs with extra leading dims broadcast cleanly; output drops the (K, 3) trailing dims."""
    pred = torch.randn(2, 5, 4, 3)  # (B=2, M=5, K=4, 3)
    gt = torch.randn(2, 5, 4, 3)
    out = min_l1_polyline(pred, gt)
    assert out.shape == (2, 5)


# ─────────────────────────────────────────────────────────────────────────
# Polygon: cyclic rotation × reflection equivalence
# ─────────────────────────────────────────────────────────────────────────


def test_polygon_perm_indices_count_is_2K():
    """K cyclic rotations forward + K cyclic rotations reverse = 2K total permutations."""
    perms = polygon_permutation_indices(4)
    assert perms.shape == (8, 4), "K=4 → 8 perms × 4 indices each"


def test_polygon_perm_indices_each_row_is_valid_permutation():
    """Every row contains each index in [0, K) exactly once."""
    perms = polygon_permutation_indices(5)
    for row in perms:
        assert set(row.tolist()) == set(range(5)), f"row {row.tolist()} is not a permutation"


def test_polygon_rejects_too_few_vertices():
    with pytest.raises(ValueError, match="at least 3"):
        polygon_permutation_indices(2)


def test_polygon_rotated_gt_returns_same_loss():
    """Cyclically rotating the GT polygon must not change the loss."""
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    base_loss = min_l1_polygon(pred, gt)
    for shift in range(4):
        rotated = torch.cat([gt[shift:], gt[:shift]], dim=0)
        rotated_loss = min_l1_polygon(pred, rotated)
        assert torch.allclose(base_loss, rotated_loss), \
            f"rotating GT by {shift} changed the loss: {base_loss.item()} vs {rotated_loss.item()}"


def test_polygon_reflected_gt_returns_same_loss():
    """Reversing the GT vertex order must not change the loss."""
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    forward = min_l1_polygon(pred, gt)
    reversed_loss = min_l1_polygon(pred, gt.flip(0))
    assert torch.allclose(forward, reversed_loss)


def test_polygon_perm_loss_picks_min_when_pred_matches_a_rotation():
    """When pred equals a cyclic rotation of GT, perm loss is zero."""
    gt = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]])
    pred = torch.cat([gt[2:], gt[:2]], dim=0)  # rotation by 2
    perm = min_l1_polygon(pred, gt)
    naive = (pred - gt).abs().mean()
    assert perm.item() == pytest.approx(0.0, abs=1e-6)
    assert naive.item() > 0.4


def test_polygon_broadcasts_on_leading_dims():
    pred = torch.randn(3, 4, 5, 3)
    gt = torch.randn(3, 4, 5, 3)
    out = min_l1_polygon(pred, gt)
    assert out.shape == (3, 4)


# ─────────────────────────────────────────────────────────────────────────
# Dispatch
# ─────────────────────────────────────────────────────────────────────────


def test_dispatch_polyline_kind_routes_to_min_l1_polyline():
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    via_dispatch = min_l1_perm_equivariant(pred, gt, geometry_kind="polyline")
    direct = min_l1_polyline(pred, gt)
    assert torch.allclose(via_dispatch, direct)


def test_dispatch_polygon_kind_routes_to_min_l1_polygon():
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    via_dispatch = min_l1_perm_equivariant(pred, gt, geometry_kind="polygon")
    direct = min_l1_polygon(pred, gt)
    assert torch.allclose(via_dispatch, direct)


def test_dispatch_unknown_kind_raises():
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    with pytest.raises(ValueError, match="polyline.*polygon"):
        min_l1_perm_equivariant(pred, gt, geometry_kind="point")


# ─────────────────────────────────────────────────────────────────────────
# best_perm_gt — align GT to L1-best perm
# ─────────────────────────────────────────────────────────────────────────


def test_best_perm_gt_polyline_returns_reverse_when_better():
    """When pred matches gt-reversed exactly, best_perm_gt returns gt reversed."""
    pred = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]])
    gt_reverse = pred.flip(0)
    aligned = best_perm_gt_polyline(pred, gt_reverse)
    # aligned should equal pred (since gt_reverse re-reversed = pred)
    assert torch.allclose(aligned, pred)


def test_best_perm_gt_polyline_returns_forward_when_better():
    """When pred matches gt-forward, best_perm_gt returns gt unchanged."""
    pred = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]])
    aligned = best_perm_gt_polyline(pred, pred.clone())
    assert torch.allclose(aligned, pred)


def test_best_perm_gt_polygon_returns_rotated_when_better():
    """When pred matches a cyclic rotation of gt, best_perm_gt returns gt rotated to match."""
    gt = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]])
    pred = torch.cat([gt[2:], gt[:2]], dim=0)  # rotation by 2
    aligned = best_perm_gt_polygon(pred, gt)
    assert torch.allclose(aligned, pred)


def test_best_perm_gt_dispatch_routes_correctly():
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    direct_pl = best_perm_gt_polyline(pred, gt)
    via_pl = best_perm_gt(pred, gt, geometry_kind="polyline")
    assert torch.allclose(direct_pl, via_pl)
    direct_pg = best_perm_gt_polygon(pred, gt)
    via_pg = best_perm_gt(pred, gt, geometry_kind="polygon")
    assert torch.allclose(direct_pg, via_pg)


# ─────────────────────────────────────────────────────────────────────────
# edge_direction_loss
# ─────────────────────────────────────────────────────────────────────────


def test_edge_direction_loss_zero_when_pred_equals_gt():
    """Identical pred and GT → zero loss."""
    pred = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]])
    gt = pred.clone()
    loss = edge_direction_loss(pred, gt, geometry_kind="polyline")
    assert loss.item() == pytest.approx(0.0, abs=1e-6)


def test_edge_direction_loss_max_when_pred_perpendicular_to_gt():
    """Perpendicular edges → cos = 0 → loss = 1."""
    pred = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])    # +x edge
    gt = torch.tensor([[0.0, 0.0, 0.0], [0.0, 1.0, 0.0]])      # +y edge
    loss = edge_direction_loss(pred, gt, geometry_kind="polyline")
    assert loss.item() == pytest.approx(1.0, abs=1e-6)


def test_edge_direction_loss_two_when_pred_antiparallel_to_gt():
    """Anti-parallel edges → cos = -1 → loss = 2.

    Note: this is what we want UNALIGNED — i.e., if a polyline is drawn forward by pred but
    reverse by GT, the edge-direction loss is 2 (very bad). This is why callers must align
    GT with ``best_perm_gt`` first; the L1 path already picks the right orientation.
    """
    pred = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    gt = torch.tensor([[1.0, 0.0, 0.0], [0.0, 0.0, 0.0]])
    loss = edge_direction_loss(pred, gt, geometry_kind="polyline")
    assert loss.item() == pytest.approx(2.0, abs=1e-6)


def test_edge_direction_loss_polygon_includes_closing_edge():
    """Polygon edges include K segments (K-1 consecutive + 1 closing); polyline has K-1."""
    # Square pred and GT — perfect match.
    sq = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]])
    loss_polygon = edge_direction_loss(sq, sq.clone(), geometry_kind="polygon")
    loss_polyline = edge_direction_loss(sq, sq.clone(), geometry_kind="polyline")
    assert loss_polygon.item() == pytest.approx(0.0, abs=1e-6)
    assert loss_polyline.item() == pytest.approx(0.0, abs=1e-6)
    # When closing edge differs (open polyline vs closed polygon), polygon loss is higher.
    bad_close = sq.clone()
    bad_close[0] = torch.tensor([5.0, 5.0, 0.0])  # break the closing edge
    poly_loss = edge_direction_loss(sq, bad_close, geometry_kind="polygon")
    line_loss = edge_direction_loss(sq, bad_close, geometry_kind="polyline")
    assert poly_loss.item() > line_loss.item(), \
        "polygon loss must be higher (it includes the broken closing edge)"


def test_edge_direction_loss_unknown_kind_raises():
    pred = torch.randn(4, 3)
    gt = torch.randn(4, 3)
    with pytest.raises(ValueError, match="polyline.*polygon"):
        edge_direction_loss(pred, gt, geometry_kind="point")
