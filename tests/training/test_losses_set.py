"""Direct unit tests for ``training.losses_set.set_prediction_loss``.

The set-prediction loss combines presence + geometry (and optional class) terms after
Hungarian matching. Heads' ``compute_loss`` tests exercise it indirectly; these tests
pin the term breakdown + gradient flow without going through any head.
"""
from __future__ import annotations

import pytest
import torch

from fusion.hungarian import Match
from training.losses_set import set_prediction_loss


def _zero_match(device=None) -> Match:
    return Match(
        pred_indices=torch.empty(0, dtype=torch.long, device=device),
        gt_indices=torch.empty(0, dtype=torch.long, device=device),
    )


def test_returns_named_term_dict():
    """Loss dict has matched/unmatched/geometry/total + class when classes supplied."""
    pred_pres = torch.zeros(1, 4, requires_grad=True)
    pred_geom = torch.zeros(1, 4, 3, 3, requires_grad=True)
    gt = [torch.zeros(2, 3, 3)]
    matches = [Match(pred_indices=torch.tensor([0, 1]), gt_indices=torch.tensor([0, 1]))]
    out = set_prediction_loss(pred_pres, pred_geom, gt, matches)
    assert set(out.keys()) == {
        "presence_matched", "presence_unmatched", "geometry", "edge_direction", "total",
    }

    pred_class = {"a": torch.zeros(1, 4, requires_grad=True)}
    gt_classes = [[{"a": 1.0}, {"a": 0.0}]]
    out2 = set_prediction_loss(
        pred_pres, pred_geom, gt, matches,
        pred_class_logits=pred_class, gt_class_per_sample=gt_classes,
    )
    assert "class" in out2 and "total" in out2


def test_empty_matches_zeroes_matched_and_geometry():
    """No GT means matched-presence + geometry are zero, unmatched-presence still nonzero."""
    pred_pres = torch.zeros(1, 4, requires_grad=True)
    pred_geom = torch.zeros(1, 4, 3, 3, requires_grad=True)
    out = set_prediction_loss(pred_pres, pred_geom, [torch.zeros(0, 3, 3)], [_zero_match()])
    assert torch.equal(out["presence_matched"], torch.zeros(()))
    assert torch.equal(out["geometry"], torch.zeros(()))
    assert float(out["presence_unmatched"]) > 0.0
    assert float(out["total"]) > 0.0


def test_all_matched_zeroes_unmatched_term():
    """When every query is matched the unmatched-presence term is zero."""
    pred_pres = torch.zeros(1, 2, requires_grad=True)
    pred_geom = torch.zeros(1, 2, 3, 3, requires_grad=True)
    gt = [torch.zeros(2, 3, 3)]
    matches = [Match(pred_indices=torch.tensor([0, 1]), gt_indices=torch.tensor([0, 1]))]
    out = set_prediction_loss(pred_pres, pred_geom, gt, matches)
    assert torch.equal(out["presence_unmatched"], torch.zeros(()))


def test_geometry_term_scales_with_l1_distance():
    """Doubling the prediction-target L1 distance roughly doubles the geometry term."""
    pred_pres = torch.zeros(1, 1)
    gt = [torch.zeros(1, 3, 3)]
    matches = [Match(pred_indices=torch.tensor([0]), gt_indices=torch.tensor([0]))]
    pred_close = torch.full((1, 1, 3, 3), 1.0)
    pred_far = torch.full((1, 1, 3, 3), 2.0)
    out_close = set_prediction_loss(pred_pres, pred_close, gt, matches)
    out_far = set_prediction_loss(pred_pres, pred_far, gt, matches)
    assert float(out_close["geometry"]) > 0
    assert abs(float(out_far["geometry"]) - 2.0 * float(out_close["geometry"])) < 1e-6


def test_geometry_term_invariant_under_polyline_reversal():
    """Reversing the GT polyline must not change the geometry loss term (perm-equivariant)."""
    pred_pres = torch.zeros(1, 1)
    pred_geom = torch.tensor([[[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]]]])
    gt_forward = torch.tensor([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]]])
    gt_reverse = gt_forward.flip(-2)
    matches = [Match(pred_indices=torch.tensor([0]), gt_indices=torch.tensor([0]))]
    out_fwd = set_prediction_loss(pred_pres, pred_geom, [gt_forward], matches, geometry_kind="polyline")
    out_rev = set_prediction_loss(pred_pres, pred_geom, [gt_reverse], matches, geometry_kind="polyline")
    assert float(out_fwd["geometry"]) == pytest.approx(float(out_rev["geometry"]), abs=1e-6)
    assert float(out_fwd["geometry"]) == pytest.approx(0.0, abs=1e-6)


def test_geometry_term_invariant_under_polygon_rotation():
    """Cyclically rotating the GT polygon must not change the loss (perm-equivariant)."""
    pred_pres = torch.zeros(1, 1)
    pred_geom = torch.tensor([[[
        [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0],
    ]]])
    gt_base = pred_geom[0]  # shape (1, 4, 3)
    gt_rotated = torch.cat([gt_base[:, 2:], gt_base[:, :2]], dim=1)  # cyclic rotation by 2
    matches = [Match(pred_indices=torch.tensor([0]), gt_indices=torch.tensor([0]))]
    out_base = set_prediction_loss(pred_pres, pred_geom, [gt_base], matches, geometry_kind="polygon")
    out_rot = set_prediction_loss(pred_pres, pred_geom, [gt_rotated], matches, geometry_kind="polygon")
    assert float(out_base["geometry"]) == pytest.approx(float(out_rot["geometry"]), abs=1e-6)
    assert float(out_base["geometry"]) == pytest.approx(0.0, abs=1e-6)


def test_edge_direction_term_present_and_zero_when_pred_equals_gt():
    """``edge_direction`` is a top-level term and is zero when pred edges == GT edges.

    Pins the per-batch loss-dict contract: the term key exists (so trainer logging doesn't
    KeyError) AND it is exactly zero when pred matches GT — i.e., the term measures an
    actual edge-direction discrepancy and isn't accidentally a constant.
    """
    pred_pres = torch.zeros(1, 1)
    pred_geom = torch.tensor([[[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]]]])
    gt = pred_geom[0]  # (1, 3, 3) — same as pred so edges match
    matches = [Match(pred_indices=torch.tensor([0]), gt_indices=torch.tensor([0]))]
    out = set_prediction_loss(pred_pres, pred_geom, [gt], matches, geometry_kind="polyline")
    assert "edge_direction" in out
    assert float(out["edge_direction"]) == pytest.approx(0.0, abs=1e-6)


def test_edge_direction_term_nonzero_when_pred_perpendicular_to_gt():
    """When pred edges are perpendicular to GT edges, the edge-direction term is positive
    even though Hungarian-aligned L1 might be smaller — pin that the term actually penalizes
    direction mismatch independently of L1.
    """
    pred_pres = torch.zeros(1, 1)
    pred_geom = torch.tensor([[[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]]])  # +x edge
    gt = torch.tensor([[[0.0, 0.0, 0.0], [0.0, 1.0, 0.0]]])           # +y edge
    matches = [Match(pred_indices=torch.tensor([0]), gt_indices=torch.tensor([0]))]
    out = set_prediction_loss(pred_pres, pred_geom, [gt], matches, geometry_kind="polyline")
    assert float(out["edge_direction"]) > 0.5  # cos=0 → loss = 1


def test_total_propagates_gradients_to_inputs():
    """``total.backward()`` produces non-zero grads on geometry + presence inputs."""
    pred_pres = torch.randn(1, 3, requires_grad=True)
    pred_geom = torch.randn(1, 3, 2, 3, requires_grad=True)
    gt = [torch.zeros(1, 2, 3)]
    matches = [Match(pred_indices=torch.tensor([0]), gt_indices=torch.tensor([0]))]
    out = set_prediction_loss(pred_pres, pred_geom, gt, matches)
    out["total"].backward()
    assert pred_geom.grad is not None and pred_geom.grad.abs().sum() > 0
    assert pred_pres.grad is not None and pred_pres.grad.abs().sum() > 0
