import numpy as np
import pytest

from core.element import MapElement, SourceInfo
from core.element_types import ElementType, RelationType
from core.geometry import OrientedBox3D, Point3D, Polygon3D, Polyline3D


def _box(x=0.0, y=0.0, z=0.0, yaw=0.0):
    return OrientedBox3D(center=Point3D(x, y, z), width=1.0, height=1.0, depth=0.1, yaw=yaw)


def test_map_element_basic_construction():
    el = MapElement(element_type=ElementType.TRAFFIC_SIGN, geometry=_box(), confidence=0.9)
    assert el.element_type is ElementType.TRAFFIC_SIGN
    assert 0.0 <= el.confidence <= 1.0
    assert el.element_id  # uuid generated


def test_map_element_rejects_invalid_confidence():
    with pytest.raises(ValueError):
        MapElement(element_type=ElementType.POLE, geometry=_box(), confidence=1.5)


def test_with_confidence_preserves_id_and_attrs():
    el = MapElement(element_type=ElementType.POLE, geometry=_box(), attributes={"x": 1}, confidence=0.5)
    el2 = el.with_confidence(0.99)
    assert el2.element_id == el.element_id
    assert el2.attributes == el.attributes
    assert el2.attributes is not el.attributes  # copied
    assert el2.confidence == 0.99


def test_geometry_polyline_shape_validation():
    with pytest.raises(ValueError):
        Polyline3D(points=np.array([1.0, 2.0, 3.0]))


def test_oriented_box_corners_shape():
    box = _box(yaw=0.5)
    corners = box.corners()
    assert corners.shape == (8, 3)


def test_relation_type_values_are_stable_strings():
    """``RelationType`` is the dispatch key in ``MapElement.attributes['relation_type']`` for
    edges emitted by ``road_topology``; serialized values must stay frozen."""
    assert RelationType.SUCCESSOR.value == "successor"
    assert RelationType.MERGE.value == "merge"
    assert RelationType.SPLIT.value == "split"
    assert {m.value for m in RelationType} == {"successor", "merge", "split"}


def test_dropped_element_types_are_gone():
    """STOP_LINE / ZEBRA_CROSSING are no longer ElementType members — they're now ``kind``s."""
    members = {m.name for m in ElementType}
    assert "STOP_LINE" not in members
    assert "ZEBRA_CROSSING" not in members
    # And LANE_MARKING was renamed to MARKING_LINE.
    assert "LANE_MARKING" not in members
    assert "MARKING_LINE" in members
