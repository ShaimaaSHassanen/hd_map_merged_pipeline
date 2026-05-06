"""Regression test for the new top-level :class:`RoadTopologyHead` ``SourceInfo`` path.

The legacy tests in ``tests/branches/test_road_topology.py`` cover the legacy class under
``branches/ground/heads/road_topology.py``. The PR-3b port at ``src/heads/road_topology.py``
needs its own coverage of the ``SourceInfo``-construction branch — a previous edit left a
stale ``_GROUND_BRANCH_REGISTRY_NAME`` reference there that would have raised ``NameError``,
but the existing fixed-conv test at line 38 of the legacy file early-returns at the empty
binary-mask gate (random-init logits don't saturate above the 0.5 affinity threshold), so
the construction line was unreachable.

This file pins:

1. The head reaches and successfully constructs ``SourceInfo`` (no ``NameError``).
2. The Option-A invariant: heads emit ``SourceInfo.branch=""`` and let the dispatcher
   post-stamp the owning branch's name. Same contract enforced for the BEV bases at
   ``test_bev_bases.test_detector_source_info_leaves_branch_unset_for_dispatcher_to_stamp``.
"""
from __future__ import annotations

import numpy as np
import torch

from _fixtures import empty_pc, pose
from core.element import MapElement
from data.sample import Sample
from heads.road_topology import RoadTopologyHead


def _bare_sample(image_size: int = 16) -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((image_size, image_size, 3), dtype=np.uint8),
        gt_elements=None,
    )


def _features(in_channels: int, size: int = 16) -> torch.Tensor:
    torch.manual_seed(0)
    return torch.randn(1, in_channels, size, size)


def test_road_topology_forward_inference_reaches_source_info_construction():
    """Saturating the affinity-channel bias forces the binary mask to be non-empty so the
    method does not early-return at line 84 — proving the ``SourceInfo`` construction at
    line 87 is reachable and doesn't ``NameError``. A 16×16 grid yields a 256-pixel
    component, which clears the default ``min_pixels=200`` size gate.
    """
    head = RoadTopologyHead(in_channels=8)
    sample = _bare_sample(image_size=16)
    with torch.no_grad():
        # Channel 0 is the road-affinity logit — bias=100 → sigmoid≈1.0, far above the
        # 0.5 threshold for every pixel.
        head.head.bias[0] = 100.0
    features = _features(8, size=16)
    elements = head.forward_inference({"ground": features}, sample)
    assert len(elements) >= 1
    for el in elements:
        assert isinstance(el, MapElement)


def test_road_topology_source_info_leaves_branch_unset_for_dispatcher_to_stamp():
    """Pins the Option-A invariant: head emits ``SourceInfo.branch=""``; ``head`` field is
    set to the head's own ``name``; ``sample_id`` is the sample's key. Mirrors
    ``test_bev_bases.test_detector_source_info_leaves_branch_unset_for_dispatcher_to_stamp``.
    """
    head = RoadTopologyHead(in_channels=8)
    sample = _bare_sample(image_size=16)
    with torch.no_grad():
        head.head.bias[0] = 100.0
    features = _features(8, size=16)
    elements = head.forward_inference({"ground": features}, sample)
    assert len(elements) >= 1
    assert elements[0].source.branch == ""
    assert elements[0].source.head == head.name
    assert elements[0].source.sample_id == sample.key
