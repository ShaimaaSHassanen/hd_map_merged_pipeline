"""ThresholdConfig.for_element looks up by attributes.kind first, then element_type."""
from core.confidence import ThresholdConfig
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Point3D, Polyline3D
import numpy as np


def _line(kind: str | None = None) -> MapElement:
    attrs = {"kind": kind} if kind else {}
    return MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[0, 0, 0], [1, 1, 0]], dtype=np.float64)),
        attributes=attrs,
    )


def test_per_kind_lookup_takes_priority_over_per_type():
    cfg = ThresholdConfig(
        default=0.7,
        thresholds={"solid": 0.55, "marking_line": 0.65},
    )
    el = _line(kind="solid")
    assert cfg.for_element(el) == 0.55  # kind beats element_type


def test_falls_back_to_element_type_when_kind_missing():
    cfg = ThresholdConfig(default=0.7, thresholds={"marking_line": 0.65})
    el = _line(kind=None)
    assert cfg.for_element(el) == 0.65


def test_falls_back_to_default_when_neither_keyed():
    cfg = ThresholdConfig(default=0.42, thresholds={})
    el = _line(kind="solid")
    assert cfg.for_element(el) == 0.42


def test_kind_present_but_unmapped_uses_element_type():
    """Element has a kind but it's not in the threshold map → fall back to element_type."""
    cfg = ThresholdConfig(default=0.7, thresholds={"marking_line": 0.65, "dashed": 0.6})
    el = _line(kind="solid")  # solid not in thresholds; marking_line is
    assert cfg.for_element(el) == 0.65


def test_from_dict_accepts_string_keys():
    cfg = ThresholdConfig.from_dict(
        {
            "default": 0.7,
            "thresholds": {
                "arrow_left": 0.85,
                "marking_line": 0.65,
            },
        }
    )
    assert cfg.thresholds == {"arrow_left": 0.85, "marking_line": 0.65}
    assert cfg.default == 0.7
