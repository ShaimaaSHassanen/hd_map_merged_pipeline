import json
from pathlib import Path

from core.element_types import ElementType
from core.geometry import BBox2D
from loaders.hd_map import HDMap


def test_signs_parsed(tmp_path: Path):
    hd_map_dir = tmp_path / "HD_Map"
    hd_map_dir.mkdir()
    signs = [
        {
            "type": "TrafficSign",
            "id": 5011,
            "deviation_extension": "",
            "lat": 53.568,
            "lon": 9.97,
            "x_utm": 564282.24,
            "y_utm": 5935899.64,
            "z_utm": 56.58,
            "yaw_utm": 100.33,
            "cls": "267",
            "shape": "circle",
            "height": 0.978,
            "width": 0.838,
        }
    ]
    (hd_map_dir / "Signs.json").write_text(json.dumps(signs))

    hd_map = HDMap.from_directory(hd_map_dir)
    assert len(hd_map) == 1
    el = hd_map.elements[0]
    assert el.element_type is ElementType.TRAFFIC_SIGN
    assert el.attributes["cls"] == "267"
    assert el.attributes["shape"] == "circle"


def test_region_query(tmp_path: Path):
    hd_map_dir = tmp_path / "HD_Map"
    hd_map_dir.mkdir()
    poles = [
        {"type": "Pole", "id": 1, "x_utm": 100.0, "y_utm": 100.0, "z_utm": 0.0},
        {"type": "Pole", "id": 2, "x_utm": 1000.0, "y_utm": 1000.0, "z_utm": 0.0},
    ]
    (hd_map_dir / "Poles.json").write_text(json.dumps(poles))

    hd_map = HDMap.from_directory(hd_map_dir)
    near = hd_map.read_in_region(BBox2D(50, 50, 150, 150))
    assert len(near) == 1
    assert near[0].element_id == "1"  # source-file id preserved as MapElement.element_id
    assert near[0].attributes["source_id"] == 1
