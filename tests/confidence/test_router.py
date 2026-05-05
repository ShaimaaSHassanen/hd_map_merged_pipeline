from confidence.router import ConfidenceRouter
from core.confidence import ThresholdConfig
from core.descriptor import UnifiedDescriptor
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Point3D


def _el(t: ElementType, conf: float) -> MapElement:
    return MapElement(element_type=t, geometry=Point3D(0, 0, 0), confidence=conf)


def test_router_splits_by_threshold():
    thresholds = ThresholdConfig(default=0.7, thresholds={ElementType.TRAFFIC_SIGN: 0.9})
    router = ConfidenceRouter(thresholds)
    desc = UnifiedDescriptor(
        elements=[
            _el(ElementType.TRAFFIC_SIGN, 0.95),  # export — above per-type threshold
            _el(ElementType.TRAFFIC_SIGN, 0.80),  # review — below per-type threshold
            _el(ElementType.POLE, 0.75),         # export — above default
            _el(ElementType.POLE, 0.50),         # review — below default
        ]
    )

    routed = router.route(desc)
    assert len(routed.export) == 2
    assert len(routed.review) == 2
    assert all(e.confidence >= 0.7 for e in routed.export)
