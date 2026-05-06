"""Per-concrete-head pins for the new top-level ``src/heads/`` package.

PR-3b adds five concrete heads (`CurbsHead`, `MarkingLineDetectorHead`,
`MarkingLineClassifierHead`, `MarkingPolygonDetectorHead`, `MarkingPolygonClassifierHead`)
plus the standalone ``RoadTopologyHead``. Most behaviour is inherited from the BEV bases
(see ``test_bev_bases.py``); these tests pin only the per-class identity bits — registry
key, ``name``, ``output_element_types``, ``element_type``, and (for classifiers) the
``default_classes`` taxonomy that's load-bearing for fusion and downstream consumers.

Also pins the ``compute_loss(features_per_branch, sample)`` ``NotImplementedError`` raise
on every new head — PR-4 will lift loss into per-head dispatch and this test should be
flipped to assert a finite scalar at that point.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

import heads as _heads  # noqa: F401  (registry side-effects)
from _fixtures import empty_pc, pose
from core.element_types import ElementType
from core.registry import registry
from data.sample import Sample
from heads.curbs import CurbsHead
from heads.marking_line import MarkingLineClassifierHead, MarkingLineDetectorHead
from heads.marking_polygon import MarkingPolygonClassifierHead, MarkingPolygonDetectorHead
from heads.road_topology import RoadTopologyHead


_NEW_HEAD_KEY_TO_CLASS = {
    "head:curb": CurbsHead,
    "head:marking_line:detector": MarkingLineDetectorHead,
    "head:marking_line:classifier": MarkingLineClassifierHead,
    "head:marking_polygon:detector": MarkingPolygonDetectorHead,
    "head:marking_polygon:classifier": MarkingPolygonClassifierHead,
    "head:road_topology": RoadTopologyHead,
}


def _bare_sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=None,
    )


@pytest.mark.parametrize("registry_key,expected_cls", list(_NEW_HEAD_KEY_TO_CLASS.items()))
def test_each_new_head_is_registered_under_its_key(registry_key, expected_cls):
    """Each PR-3b head is reachable by its ``head:<element_type>[:<class>]`` registry key."""
    assert registry.get_head(registry_key) is expected_cls


def test_curbs_head_identity():
    head = CurbsHead(in_channels=8)
    assert head.name == "curbs"
    assert head.output_element_types == (ElementType.CURB,)
    assert head.element_type is ElementType.CURB
    assert head.attend_to == ["ground"]


def test_marking_line_detector_identity():
    head = MarkingLineDetectorHead(in_channels=8)
    assert head.name == "marking_line_detector"
    assert head.output_element_types == (ElementType.MARKING_LINE,)
    assert head.element_type is ElementType.MARKING_LINE


def test_marking_line_classifier_default_classes_are_taxonomy_aligned():
    """Default classes match the 3DHD line taxonomy in ``loaders/hd_map.py`` (solid / dashed / stop_line)."""
    head = MarkingLineClassifierHead(in_channels=8)
    assert head.name == "marking_line_classifier"
    assert head.element_type is ElementType.MARKING_LINE
    assert head.default_classes == ["solid", "dashed", "stop_line"]
    assert set(head.classifier.class_names) == {"solid", "dashed", "stop_line"}


def test_marking_polygon_detector_identity():
    head = MarkingPolygonDetectorHead(in_channels=8)
    assert head.name == "marking_polygon_detector"
    assert head.output_element_types == (ElementType.MARKING_POLYGON,)


def test_marking_polygon_classifier_default_classes_match_3dhd_taxonomy():
    """Pedestrian crossing + chevron + 8 arrow variants — the 10 polygon classes the loader emits."""
    head = MarkingPolygonClassifierHead(in_channels=8)
    expected = {
        "pedestrian_crossing",
        "chevron",
        "arrow_left",
        "arrow_straight",
        "arrow_right",
        "arrow_straight_left",
        "arrow_straight_right",
        "arrow_deflection_left",
        "arrow_deflection_right",
        "arrow_left_right",
    }
    assert set(head.default_classes) == expected
    assert set(head.classifier.class_names) == expected


def test_road_topology_head_identity_and_three_output_channels():
    """Road-topology emits LANE + RELATION; backbone reduction is 3 channels (affinity + sin + cos)."""
    head = RoadTopologyHead(in_channels=8)
    assert head.name == "road_topology"
    assert set(head.output_element_types) == {ElementType.LANE, ElementType.RELATION}
    assert head.attend_to == ["ground"]
    assert head.head.out_channels == 3


@pytest.mark.parametrize("head_factory", [
    lambda: CurbsHead(in_channels=8),
    lambda: MarkingLineDetectorHead(in_channels=8),
    lambda: MarkingLineClassifierHead(in_channels=8),
    lambda: MarkingPolygonDetectorHead(in_channels=8),
    lambda: MarkingPolygonClassifierHead(in_channels=8),
    lambda: RoadTopologyHead(in_channels=8),
])
def test_compute_loss_raises_not_implemented_on_every_new_head(head_factory):
    """PR-4 marker: every new head's ``compute_loss(features_per_branch, sample)`` raises today.

    When PR-4 lifts loss computation into per-head dispatch, these raises disappear and this
    test should be replaced with a finite-scalar assertion. The pin is here so reviewers spot
    the moment to flip it.
    """
    head = head_factory()
    sample = _bare_sample()
    with pytest.raises(NotImplementedError):
        head.compute_loss({"ground": torch.zeros(1, 8, 8, 8)}, sample)
