"""Direct unit tests for ``fusion.hungarian.hungarian_match_batch``.

The Hungarian matcher is the entry point from a head's predicted query bank to its
ground-truth element list. Heads' ``compute_loss`` tests cover it indirectly; these tests
pin the contract without going through any head.
"""
from __future__ import annotations

import pytest
import torch

from fusion.hungarian import Match, hungarian_match_batch


def test_polyline_kind_matches_predictions_to_reverse_oriented_gt():
    """Pred matching a reverse-oriented GT polyline must still get matched (zero cost path).

    Without permutation-equivariant cost, the matcher would see a large L1 distance and
    potentially reject the match in favor of a worse-but-aligned candidate. With it, the
    match is exact (cost ≈ 0).
    """
    pred_geom = torch.tensor([[
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]],   # forward
        [[5.0, 5.0, 5.0], [6.0, 6.0, 6.0], [7.0, 7.0, 7.0]],   # far away
    ]])
    pred_pres = torch.zeros(1, 2)
    gt_reverse = torch.tensor([[[2.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 0.0]]])
    matches = hungarian_match_batch(pred_geom, pred_pres, [gt_reverse], geometry_kind="polyline")
    assert int(matches[0].pred_indices.item()) == 0, \
        "matcher must pick query 0 (matches reverse-oriented GT) over query 1 (far away)"


def test_polygon_kind_matches_predictions_to_rotated_gt():
    """Pred matching a cyclically-rotated GT polygon must still get matched."""
    pred_geom = torch.tensor([[[
        [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0],
    ]]])
    pred_pres = torch.zeros(1, 1)
    gt_rotated = torch.tensor([[
        [1.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0],
    ]])  # gt rotated by 2 vs pred
    matches = hungarian_match_batch(pred_geom, pred_pres, [gt_rotated], geometry_kind="polygon")
    assert len(matches[0]) == 1
    # Confirm cost was actually zero by re-computing
    from fusion.hungarian import _l1_geometry_cost
    cost = _l1_geometry_cost(pred_geom[0], gt_rotated, geometry_kind="polygon")
    assert cost.min().item() == pytest.approx(0.0, abs=1e-6)


def test_empty_gt_yields_empty_match():
    """Sample with zero GT elements returns a zero-length ``Match``."""
    pred_geom = torch.zeros(1, 4, 3, 3)
    pred_pres = torch.zeros(1, 4)
    matches = hungarian_match_batch(pred_geom, pred_pres, [torch.zeros(0, 3, 3)])
    assert len(matches) == 1
    assert len(matches[0]) == 0
    assert matches[0].pred_indices.numel() == 0
    assert matches[0].gt_indices.numel() == 0


def test_single_query_single_gt_match():
    """One query + one GT element yields ``pred_indices=[0]`` / ``gt_indices=[0]``."""
    pred_geom = torch.zeros(1, 1, 3, 3)
    pred_pres = torch.zeros(1, 1)
    gt = [torch.zeros(1, 3, 3)]
    [match] = hungarian_match_batch(pred_geom, pred_pres, gt)
    assert match.pred_indices.tolist() == [0]
    assert match.gt_indices.tolist() == [0]


def test_multi_batch_returns_one_match_per_sample():
    """Different per-sample GT counts produce per-sample match lengths."""
    pred_geom = torch.zeros(3, 5, 3, 3)
    pred_pres = torch.zeros(3, 5)
    gt = [torch.zeros(0, 3, 3), torch.zeros(2, 3, 3), torch.zeros(4, 3, 3)]
    matches = hungarian_match_batch(pred_geom, pred_pres, gt)
    assert [len(m) for m in matches] == [0, 2, 4]
    for m in matches:
        assert isinstance(m, Match)
        assert m.pred_indices.shape == m.gt_indices.shape


def test_zero_geometry_weight_prefers_high_presence_queries():
    """When ``weight_geometry=0`` only presence drives matching — the high-logit query wins."""
    pred_geom = torch.zeros(1, 3, 2, 3)
    pred_pres = torch.tensor([[-5.0, 5.0, -5.0]])
    gt = [torch.zeros(1, 2, 3)]
    [match] = hungarian_match_batch(
        pred_geom, pred_pres, gt, weight_geometry=0.0, weight_presence=1.0
    )
    assert match.pred_indices.tolist() == [1]
    assert match.gt_indices.tolist() == [0]


def test_mismatched_batch_sizes_raise():
    """Batch dimensions of all three inputs must agree."""
    pred_geom = torch.zeros(1, 4, 3, 3)
    pred_pres = torch.zeros(2, 4)
    gt = [torch.zeros(1, 3, 3), torch.zeros(1, 3, 3), torch.zeros(1, 3, 3)]
    with pytest.raises(ValueError, match="batch size"):
        hungarian_match_batch(pred_geom, pred_pres, gt)
