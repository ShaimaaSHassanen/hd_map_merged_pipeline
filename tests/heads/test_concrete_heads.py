"""Per-concrete-head identity pins for the top-level ``src/heads/`` package.

Concrete heads:

- :class:`CurbsHead` (``head:curb``) — single-class polyline.
- :class:`MarkingLineHead` (``head:marking_line``) — polyline + per-class.
- :class:`MarkingPolygonHead` (``head:marking_polygon``) — polygon + per-class.
- :class:`RoadTopologyHead` (``head:road_topology``) — lane polyline + relation derivation.

Most behaviour is inherited from the bases (see ``test_bev_bases.py``); these tests pin
only the per-class identity bits — registry key, ``name``, ``output_element_types``,
``element_type``, and the ``default_classes`` taxonomy.
"""
from __future__ import annotations

import pytest

import heads as _heads  # noqa: F401  (registry side-effects)
from _fixtures import make_query_decoder
from core.element_types import ElementType
from core.registry import registry
from heads.curbs import CurbsHead
from heads.marking_line import MarkingLineHead
from heads.marking_polygon import MarkingPolygonHead
from heads.road_topology import RoadTopologyHead


def _polyline_decoder():
    return make_query_decoder(d_model=8, num_points=8)


def _polygon_decoder():
    return make_query_decoder(d_model=8, num_points=8)


_NEW_HEAD_KEY_TO_CLASS = {
    "head:curb": CurbsHead,
    "head:marking_line": MarkingLineHead,
    "head:marking_polygon": MarkingPolygonHead,
    "head:road_topology": RoadTopologyHead,
}


@pytest.mark.parametrize("registry_key,expected_cls", list(_NEW_HEAD_KEY_TO_CLASS.items()))
def test_each_head_is_registered_under_its_key(registry_key, expected_cls):
    """Each head is reachable by its ``head:<element_type>`` registry key."""
    assert registry.get_head(registry_key) is expected_cls


def test_curbs_head_identity():
    head = CurbsHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    assert head.name == "curbs"
    assert head.output_element_types == (ElementType.CURB,)
    assert head.element_type is ElementType.CURB
    assert head.attend_to == ["ground"]


def test_marking_line_head_default_classes_are_taxonomy_aligned():
    """Default classes match the 3DHD line taxonomy (``solid`` / ``dashed`` / ``stop_line``)."""
    head = MarkingLineHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    assert head.name == "marking_line"
    assert head.element_type is ElementType.MARKING_LINE
    assert head.default_classes == ["solid", "dashed", "stop_line"]
    assert set(head.classes) == {"solid", "dashed", "stop_line"}


def test_marking_polygon_head_default_classes_match_3dhd_taxonomy():
    """Pedestrian crossing + chevron + 8 arrow variants — 10 polygon classes the loader emits."""
    head = MarkingPolygonHead(decoder=_polygon_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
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
    assert set(head.classes) == expected


def test_road_topology_head_emits_lane_and_relation_element_types():
    head = RoadTopologyHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    assert head.name == "road_topology"
    assert set(head.output_element_types) == {ElementType.LANE, ElementType.RELATION}
    assert head.attend_to == ["ground"]
