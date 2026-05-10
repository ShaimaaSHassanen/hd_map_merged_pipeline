"""Direct tests for ``core.class_taxonomy`` — the per-class kind / element-type tables
plus :func:`make_seg_map_element`, the single ``MapElement`` constructor used by both the
per-sample unified-seg head and the offline aggregator.

Pinning these here prevents the per-sample and aggregator paths from drifting apart on
their emitted shape. The integration tests in ``tests/heads/`` and ``tests/aggregation/``
exercise the constructor through their respective callers — these tests pin the
constructor's contract directly.
"""
from __future__ import annotations

import numpy as np
import pytest

from core.class_taxonomy import (
    CLASS_TO_ELEMENT_TYPE,
    CLASS_TO_KIND,
    make_seg_map_element,
)
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D


def test_class_to_kind_and_element_type_keys_align():
    """Both tables must share the same class names — drift would silently drop a class
    from one path or the other."""
    assert set(CLASS_TO_KIND.keys()) == set(CLASS_TO_ELEMENT_TYPE.keys())


def test_curb_naming_matches_3dhd_taxonomy():
    """Regression: the table uses ``high_curb`` / ``low_curb`` (3DHD canonical) — the
    pre-fix bug spelled them ``curb_high`` / ``curb_low`` and silently dropped every
    curb GT. This file is the single source of truth so the spelling lives here.
    """
    assert "high_curb" in CLASS_TO_KIND
    assert "low_curb" in CLASS_TO_KIND
    assert "curb_high" not in CLASS_TO_KIND
    assert "curb_low" not in CLASS_TO_KIND
    assert CLASS_TO_ELEMENT_TYPE["high_curb"] is ElementType.CURB
    assert CLASS_TO_ELEMENT_TYPE["low_curb"] is ElementType.CURB


def test_make_seg_map_element_polyline_class_returns_polyline_geometry():
    """``high_curb`` is a polyline class → emitted geometry is a :class:`Polyline3D`."""
    pts = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)
    el = make_seg_map_element("high_curb", pts, confidence=0.7, source_head="bev_unified_seg")
    assert isinstance(el.geometry, Polyline3D)
    assert el.element_type is ElementType.CURB
    assert el.attributes["kind"] == "high_curb"
    assert el.confidence == pytest.approx(0.7)
    assert el.source.head == "bev_unified_seg"


def test_make_seg_map_element_polygon_class_returns_polygon_geometry():
    """``pedestrian_crossing`` is a polygon class → emitted geometry is a :class:`Polygon3D`."""
    pts = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    el = make_seg_map_element("pedestrian_crossing", pts, confidence=0.6, source_head="bev_unified_seg")
    assert isinstance(el.geometry, Polygon3D)
    assert el.element_type is ElementType.MARKING_POLYGON
    assert el.attributes["kind"] == "pedestrian_crossing"


def test_make_seg_map_element_clips_confidence_into_unit_range():
    """Confidence outside [0, 1] is clipped — sigmoid floats slightly outside the range
    after numerical jitter must not propagate to downstream consumers."""
    pts = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)
    el_low = make_seg_map_element("lane", pts, confidence=-0.5, source_head="x")
    el_high = make_seg_map_element("lane", pts, confidence=1.7, source_head="x")
    assert el_low.confidence == 0.0
    assert el_high.confidence == 1.0


def test_make_seg_map_element_merges_extra_attrs_alongside_kind():
    """``extra_attrs`` adds free-form tags but never clobbers the canonical ``kind`` key."""
    pts = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)
    el = make_seg_map_element(
        "lane", pts, confidence=0.8, source_head="aggregated_lane",
        extra_attrs={"aggregated": True, "tile": "0_0"},
    )
    assert el.attributes["kind"] == "lane"
    assert el.attributes["aggregated"] is True
    assert el.attributes["tile"] == "0_0"


def test_make_seg_map_element_rejects_unknown_class():
    """An unknown class name raises ``KeyError`` — silent fall-through would emit an
    element with no element-type, which downstream stages would mis-handle."""
    pts = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)
    with pytest.raises(KeyError):
        make_seg_map_element("not_a_real_class", pts, confidence=0.5, source_head="x")


def test_make_seg_map_element_propagates_sample_id_to_source():
    """``sample_id`` lands in ``SourceInfo.sample_id`` so per-sample provenance stays
    attached to per-sample outputs (aggregated elements pass an empty string)."""
    pts = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)
    el = make_seg_map_element("lane", pts, confidence=0.5, source_head="bev_unified_seg", sample_id="STUB_000123")
    assert el.source.sample_id == "STUB_000123"
