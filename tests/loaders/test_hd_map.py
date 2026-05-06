import json
from pathlib import Path

from core.element_types import ElementType
from core.geometry import BBox2D, Polyline3D
from loaders.hd_map import HDMap
from loaders.taxonomies.three_dhd import THREE_DHD_TAXONOMY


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


def test_markings_line_kind_normalized_via_taxonomy(tmp_path: Path):
    """3DHD's ``solid_line`` / ``dashed_line`` cls values are normalized to ``solid`` / ``dashed`` via the taxonomy."""
    hd_map_dir = tmp_path / "HD_Map"
    hd_map_dir.mkdir()
    markings = [
        {
            "type": "Marking_Line",
            "id": "100",
            "points_utm": [[100.0, 100.0, 0.0], [110.0, 100.0, 0.0]],
            "cls": "solid_line",
            "color": "white",
        },
        {
            "type": "Marking_Line",
            "id": "101",
            "points_utm": [[100.0, 110.0, 0.0], [110.0, 110.0, 0.0]],
            "cls": "dashed_line",
            "color": "white",
        },
    ]
    (hd_map_dir / "Markings_Line.json").write_text(json.dumps(markings))

    hd_map = HDMap.from_directory(hd_map_dir, taxonomy=THREE_DHD_TAXONOMY)
    by_cls = {el.attributes["cls"]: el for el in hd_map.elements}
    assert by_cls["solid_line"].element_type is ElementType.MARKING_LINE
    assert by_cls["solid_line"].attributes["kind"] == "solid"
    assert by_cls["dashed_line"].attributes["kind"] == "dashed"


def test_polygon_stop_line_promoted_to_polyline(tmp_path: Path):
    """3DHD stores ``stop_line`` as a polygon; the taxonomy promotes it to a centerline polyline
    so the marking_line detector can share its features."""
    hd_map_dir = tmp_path / "HD_Map"
    hd_map_dir.mkdir()
    # A thin elongated rectangle (5 m long × 0.3 m wide) along the x axis at y=100.
    polygon = [
        [100.0, 100.0, 50.0],
        [105.0, 100.0, 50.0],
        [105.0, 100.3, 50.0],
        [100.0, 100.3, 50.0],
    ]
    entries = [
        {
            "type": "Marking_Polygon_Ordinary",
            "id": 9001,
            "points_utm": polygon,
            "cls": "stop_line",
            "color": "white",
        }
    ]
    (hd_map_dir / "Markings_Polygon_Ordinary.json").write_text(json.dumps(entries))

    hd_map = HDMap.from_directory(hd_map_dir, taxonomy=THREE_DHD_TAXONOMY)
    assert len(hd_map) == 1
    el = hd_map.elements[0]
    assert el.element_type is ElementType.MARKING_LINE  # promoted from polygon
    assert isinstance(el.geometry, Polyline3D)
    assert el.geometry.points.shape == (2, 3)  # centerline endpoints
    assert el.attributes["kind"] == "stop_line"
    assert "width_m" in el.attributes
    assert el.attributes["width_m"] > 0
    assert "source_polygon_utm" in el.attributes


def test_lane_topology_relations_derived(tmp_path: Path):
    """Successor / split / merge ``RELATION`` elements are synthesized from lane connectivity.

    Topology:
        L1 ──→ L2 ──┐
                    ├──→ L4
        L3 ────────┘
    L1 has one successor (L2) → ``successor``.
    L2 has one successor (L4), but L4 has 2 predecessors (L2 + L3) → ``merge``.
    L3 has one successor (L4) → also ``merge``.
    L4 has no successors → no edge emitted.
    No lane has > 1 successor here so there's no ``split`` in this fixture.
    """
    hd_map_dir = tmp_path / "HD_Map"
    hd_map_dir.mkdir()
    lanes = [
        {
            "type": "Lane_Ordinary",
            "id": 1,
            "points_utm": [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]],
            "successors": [2],
            "connection_type": "continuation",
            "width": 350,
        },
        {
            "type": "Lane_Ordinary",
            "id": 2,
            "points_utm": [[10.0, 0.0, 0.0], [20.0, 0.0, 0.0]],
            "successors": [4],
            "connection_type": "continuation",
            "width": 350,
        },
        {
            "type": "Lane_Ordinary",
            "id": 3,
            "points_utm": [[10.0, 5.0, 0.0], [20.0, 0.0, 0.0]],
            "successors": [4],
            "connection_type": "continuation",
            "width": 350,
        },
        {
            "type": "Lane_Ordinary",
            "id": 4,
            "points_utm": [[20.0, 0.0, 0.0], [30.0, 0.0, 0.0]],
            "successors": [],
            "connection_type": "continuation",
            "width": 350,
        },
    ]
    (hd_map_dir / "Lanes_Ordinary.json").write_text(json.dumps(lanes))

    hd_map = HDMap.from_directory(hd_map_dir)
    relations = [el for el in hd_map.elements if el.element_type is ElementType.RELATION]
    assert len(relations) == 3

    by_pair = {(r.attributes["from_lane_id"], r.attributes["to_lane_id"]): r for r in relations}
    assert by_pair[(1, 2)].attributes["relation_type"] == "successor"
    assert by_pair[(2, 4)].attributes["relation_type"] == "merge"  # L4 has 2 predecessors
    assert by_pair[(3, 4)].attributes["relation_type"] == "merge"

    # endpoints_utm matches the lane geometry — last point of source → first of target.
    rel_1_2 = by_pair[(1, 2)]
    assert rel_1_2.attributes["endpoints_utm"] == [[10.0, 0.0], [10.0, 0.0]]


def test_lane_split_relation_derived(tmp_path: Path):
    """A lane with multiple successors emits ``split`` relations, one per successor."""
    hd_map_dir = tmp_path / "HD_Map"
    hd_map_dir.mkdir()
    lanes = [
        {
            "type": "Lane_Ordinary",
            "id": 1,
            "points_utm": [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]],
            "successors": [2, 3],
            "width": 350,
        },
        {
            "type": "Lane_Ordinary",
            "id": 2,
            "points_utm": [[10.0, 0.0, 0.0], [20.0, 5.0, 0.0]],
            "successors": [],
            "width": 350,
        },
        {
            "type": "Lane_Ordinary",
            "id": 3,
            "points_utm": [[10.0, 0.0, 0.0], [20.0, -5.0, 0.0]],
            "successors": [],
            "width": 350,
        },
    ]
    (hd_map_dir / "Lanes_Ordinary.json").write_text(json.dumps(lanes))

    hd_map = HDMap.from_directory(hd_map_dir)
    relations = [el for el in hd_map.elements if el.element_type is ElementType.RELATION]
    assert len(relations) == 2
    for rel in relations:
        assert rel.attributes["relation_type"] == "split"
        assert rel.attributes["from_lane_id"] == 1


def test_other_polygons_remain_polygons(tmp_path: Path):
    """Non-stop-line polygons (zebras, chevrons, arrows) stay as MARKING_POLYGON."""
    hd_map_dir = tmp_path / "HD_Map"
    hd_map_dir.mkdir()
    polygon = [[100.0, 100.0, 50.0], [105.0, 100.0, 50.0], [105.0, 105.0, 50.0], [100.0, 105.0, 50.0]]
    entries = [
        {
            "type": "Marking_Polygon_Ordinary",
            "id": 9002,
            "points_utm": polygon,
            "cls": "zebra_marking",
            "color": "white",
        }
    ]
    (hd_map_dir / "Markings_Polygon_Ordinary.json").write_text(json.dumps(entries))

    hd_map = HDMap.from_directory(hd_map_dir, taxonomy=THREE_DHD_TAXONOMY)
    assert len(hd_map) == 1
    el = hd_map.elements[0]
    assert el.element_type is ElementType.MARKING_POLYGON
    assert el.attributes["kind"] == "pedestrian_crossing"  # zebra_marking → pedestrian_crossing
