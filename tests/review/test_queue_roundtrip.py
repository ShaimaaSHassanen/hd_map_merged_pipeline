from pathlib import Path

import numpy as np

from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import OrientedBox3D, Point3D, Polygon3D, Polyline3D
from review.queue import ReviewQueue


def test_roundtrip_all_geometry_kinds(tmp_path: Path):
    elements = [
        MapElement(
            element_type=ElementType.TRAFFIC_SIGN,
            geometry=OrientedBox3D(center=Point3D(1, 2, 3, "utm"), width=0.8, height=0.9, depth=0.1, yaw=1.5),
            attributes={"cls": "267", "shape": "circle"},
            confidence=0.42,
            descriptor=np.array([0.1, 0.2, 0.3], dtype=np.float32),
            source=SourceInfo(branch="aerial_3d", head="traffic_sign", sample_id="OP_1/000001"),
        ),
        MapElement(
            element_type=ElementType.MARKING_LINE,
            geometry=Polyline3D(points=np.array([[0, 0, 0], [1, 1, 0]], dtype=np.float64)),
            confidence=0.7,
        ),
        MapElement(
            element_type=ElementType.MARKING_POLYGON,
            geometry=Polygon3D(points=np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype=np.float64)),
            confidence=0.8,
        ),
    ]

    queue_path = tmp_path / "queue.jsonl"
    queue = ReviewQueue(queue_path)
    n = queue.append(elements)
    assert n == 3

    loaded = list(ReviewQueue(queue_path))
    assert len(loaded) == 3
    assert loaded[0].element_type is ElementType.TRAFFIC_SIGN
    assert loaded[0].attributes["cls"] == "267"
    assert loaded[0].source.branch == "aerial_3d"
    np.testing.assert_allclose(loaded[0].descriptor, [0.1, 0.2, 0.3], atol=1e-6)
    assert loaded[1].element_type is ElementType.MARKING_LINE
    assert loaded[2].element_type is ElementType.MARKING_POLYGON
