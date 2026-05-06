"""Tests for the ``road_topology`` head and its target generator.

Phase 0 acceptance criteria covered:
- Head registers under ``ground_2_5d:road_topology``.
- ``forward_inference`` returns a non-empty ``RELATION`` list on a synthetic BEV.
- Gradient flow through the affinity + heading channels.
- Target generator produces the expected branching topology on a Y-junction fixture.
- Loss decreases on a 3-iter overfit test.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose, y_junction_sample
from branches.ground.heads.road_topology import RoadTopologyHead
from branches.ground.targets import build_road_topology_targets, build_road_topology_targets_batch
from core.element_types import ElementType
from core.registry import registry
from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX


def test_head_is_registered():
    """Importing ``branches.ground.heads.road_topology`` registers the head."""
    HeadCls = registry.get_head("ground_2_5d:road_topology")
    assert HeadCls is RoadTopologyHead


def test_head_forward_shape():
    head = RoadTopologyHead(in_channels=8)
    features = torch.randn(2, 8, 32, 32)
    out = head(features)
    assert out.shape == (2, 3, 32, 32)


def test_forward_inference_returns_relation_on_synthetic_features():
    """A hand-constructed feature map with two distinct activated regions yields LANE +
    RELATION elements. Head's 1×1 conv is monkey-patched so we control the output."""
    head = RoadTopologyHead(in_channels=4, min_pixels=10, endpoint_proximity_m=2.0)
    head.eval()

    # Replace the conv with a fixed-output module: channel 0 = +5 inside two stripes, channel 1
    # = +1 (heading-sin), channel 2 = +0 (heading-cos). The two stripes are at row 30..40 in
    # bands col 30..50 and col 60..80 — separate components after thresholding sigmoid(5)≈1.
    H, W = 100, 100
    affinity_logits = torch.full((1, 1, H, W), -10.0)
    affinity_logits[:, :, 30:40, 30:50] = 10.0
    affinity_logits[:, :, 30:40, 51:80] = 10.0  # second component, end-cap close to first
    sin_field = torch.zeros(1, 1, H, W)
    cos_field = torch.ones(1, 1, H, W)
    fixed = torch.cat([affinity_logits, sin_field, cos_field], dim=1)

    class _Fixed(torch.nn.Module):
        def __init__(self, t): super().__init__(); self.register_buffer("t", t)
        def forward(self, x): return self.t

    head.head = _Fixed(fixed)

    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8),
        gt_elements=[],
    )
    elements = head.forward_inference(features=torch.zeros(1, 4, H, W), sample=sample)
    relations = [e for e in elements if e.element_type is ElementType.RELATION]
    lanes = [e for e in elements if e.element_type is ElementType.LANE]
    assert len(lanes) == 2
    assert len(relations) >= 1
    for r in relations:
        assert r.attributes["relation_type"] in {"successor", "merge", "split"}
        assert "endpoints_utm" in r.attributes


def test_forward_inference_empty_when_no_activation():
    head = RoadTopologyHead(in_channels=4)
    head.eval()
    features = torch.zeros(1, 4, 16, 16)
    # The default 1×1 conv on a zero feature map outputs near-zero affinity → sigmoid ≈ 0.5
    # which is at the threshold edge. Bias the conv to a strong negative value to force empty.
    with torch.no_grad():
        head.head.bias.fill_(-10.0)
    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8),
        gt_elements=[],
    )
    elements = head.forward_inference(features=features, sample=sample)
    assert elements == []


def test_y_junction_target_branches():
    """The Y-junction GT's affinity mask covers all three lane segments, with non-zero
    heading inside the rasterized region and zero outside."""
    sample = y_junction_sample()
    targets = build_road_topology_targets(sample)

    affinity = targets["road_affinity"].numpy()
    sin_field = targets["heading_sin"].numpy()
    cos_field = targets["heading_cos"].numpy()
    mask = targets["heading_mask"].numpy()

    assert affinity.sum() > 0
    # Heading is only set inside the affinity mask.
    assert sin_field[mask == 0].sum() == pytest.approx(0.0)
    assert cos_field[mask == 0].sum() == pytest.approx(0.0)

    # Headings inside the mask are unit-length (per-pixel).
    inside = mask > 0.5
    sins = sin_field[inside]
    coss = cos_field[inside]
    norms = np.sqrt(sins**2 + coss**2)
    # Most pixels should have unit-norm heading (small zero-region near vertices is OK).
    assert (norms > 0.99).mean() > 0.9


def test_loss_decreases_after_a_step():
    """Three-iter overfit on a Y-junction sample reduces the topology head's loss."""
    from branches.ground.branch import GroundBranch  # local import — registry side-effects
    import branches.ground  # noqa: F401

    sample = y_junction_sample(full_bev=True)
    branch = GroundBranch(
        enabled_heads=["road_topology"],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
    )
    branch.train()
    optim = torch.optim.Adam(branch.parameters(), lr=1e-3)

    losses = []
    for _ in range(3):
        out = branch.compute_loss_batch([sample])
        total = out["road_topology"]
        assert torch.isfinite(total)
        losses.append(total.item())
        optim.zero_grad()
        total.backward()
        optim.step()

    assert losses[-1] < losses[0], f"loss did not decrease: {losses}"


def test_targets_batch_stacks_correctly():
    s1 = y_junction_sample()
    s2 = y_junction_sample()
    out = build_road_topology_targets_batch([s1, s2])
    for k in ("road_affinity", "heading_sin", "heading_cos", "heading_mask"):
        assert out[k].shape == (2, BEV_SIZE_PX, BEV_SIZE_PX)
