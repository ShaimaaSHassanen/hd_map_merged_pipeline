from core.descriptor import UnifiedDescriptor
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Point3D
from fusion.deduplication import deduplicate_across_branches


def _el(x: float, y: float, z: float, conf: float) -> MapElement:
    return MapElement(element_type=ElementType.POLE, geometry=Point3D(x, y, z), confidence=conf)


def test_dedup_keeps_higher_confidence():
    desc = UnifiedDescriptor(elements=[_el(0, 0, 0, 0.9), _el(0.1, 0.1, 0.0, 0.6)])
    out = deduplicate_across_branches(desc, distance_threshold_m=0.5)
    assert len(out) == 1
    assert out.elements[0].confidence == 0.9


def test_dedup_keeps_distant_neighbors():
    desc = UnifiedDescriptor(elements=[_el(0, 0, 0, 0.9), _el(2, 2, 0, 0.6)])
    out = deduplicate_across_branches(desc, distance_threshold_m=0.5)
    assert len(out) == 2
