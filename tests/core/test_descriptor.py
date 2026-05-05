import numpy as np

from core.descriptor import UnifiedDescriptor
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Point3D


def _el(t: ElementType, conf: float, dim: int | None = None):
    desc = np.ones(dim, dtype=np.float32) if dim else None
    return MapElement(element_type=t, geometry=Point3D(0, 0, 0), confidence=conf, descriptor=desc)


def test_activations_per_element():
    d = UnifiedDescriptor(elements=[_el(ElementType.POLE, 0.4), _el(ElementType.POLE, 0.9)])
    assert list(d.activations) == [0.4, 0.9]


def test_descriptor_matrix_when_uniform():
    d = UnifiedDescriptor(elements=[_el(ElementType.POLE, 1.0, 8), _el(ElementType.POLE, 0.5, 8)])
    m = d.descriptor_matrix
    assert m is not None and m.shape == (2, 8)


def test_descriptor_matrix_none_when_mismatched():
    d = UnifiedDescriptor(elements=[_el(ElementType.POLE, 1.0, 8), _el(ElementType.POLE, 1.0, 16)])
    assert d.descriptor_matrix is None


def test_filter_by_type():
    d = UnifiedDescriptor(elements=[_el(ElementType.POLE, 1.0), _el(ElementType.TRAFFIC_SIGN, 1.0)])
    out = d.filter_by_type(ElementType.POLE)
    assert len(out) == 1
    assert out.elements[0].element_type is ElementType.POLE
