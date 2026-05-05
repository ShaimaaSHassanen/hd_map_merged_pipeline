from pathlib import Path

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import OrientedBox3D, Point3D
from export.lanelet2 import Lanelet2Exporter


def test_lanelet2_writes_parseable_xml(tmp_path: Path):
    elements = [
        MapElement(
            element_type=ElementType.TRAFFIC_SIGN,
            # Use a UTM32N coord near Hamburg to ensure pyproj projection succeeds.
            geometry=OrientedBox3D(center=Point3D(564000.0, 5934000.0, 50.0, "utm"), width=0.8, height=0.9, depth=0.1, yaw=0.0),
            attributes={"cls": "267"},
            confidence=0.95,
        ),
    ]
    exp = Lanelet2Exporter(source_crs="EPSG:32632")
    out = exp.export(elements, tmp_path)
    assert out.exists()

    from lxml import etree

    tree = etree.parse(str(out))
    root = tree.getroot()
    assert root.tag == "osm"
    nodes = root.findall("node")
    assert len(nodes) >= 1
    tags = root.find("node").findall("tag")
    keys = {t.get("k") for t in tags}
    assert "type" in keys
    assert "hd_map_pipeline:confidence" in keys
