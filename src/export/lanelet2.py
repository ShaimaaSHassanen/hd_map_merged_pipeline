"""Lanelet2 exporter — emits an OSM-XML file consumable by Autoware / lanelet2 tools.

Skeleton: writes a syntactically valid but minimally-populated OSM document. Per-element-type
mapping is deferred — see [README.md](README.md). Today the exporter writes one ``<node>`` per
``MapElement`` with rich tag metadata so downstream tooling can at least geo-reference everything.
"""
from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from lxml import etree
from pyproj import Transformer

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import OrientedBox3D, Point3D, Polygon3D, Polyline3D
from core.registry import register_exporter
from export.base import ExporterBase

log = logging.getLogger(__name__)


# Mapping table — defines which OSM key/value tags each element type emits. Unsupported types
# fall through to a generic ``hd_map_pipeline:type=<value>`` tag and a warning.
# Per-shape default Lanelet2 tags. The exporter additionally writes a `kind` tag from
# `MapElement.attributes.kind` when present (e.g. `kind=stop_line`, `kind=arrow_left`) — this is
# how per-class info from the detect-then-classify heads survives into the export.
_ELEMENT_TYPE_TAGS: dict[ElementType, dict[str, str]] = {
    ElementType.MARKING_LINE: {"type": "line_thin"},
    ElementType.MARKING_POLYGON: {"type": "road_marking"},
    ElementType.CURB: {"type": "curbstone"},
    ElementType.LANE: {"type": "line_thin", "subtype": "lane_centerline"},
    ElementType.TRAFFIC_SIGN: {"type": "traffic_sign"},
    ElementType.TRAFFIC_LIGHT: {"type": "traffic_light"},
    ElementType.POLE: {"type": "pole"},
    ElementType.CONSTRUCTION_OBSTACLE: {"type": "construction_obstacle"},
    ElementType.CONSTRUCTION_SITE: {"type": "construction_zone"},
    ElementType.RELATION: {"type": "relation"},
}


@register_exporter("lanelet2")
class Lanelet2Exporter(ExporterBase):
    name = "lanelet2"
    extension = ".osm"

    def __init__(self, source_crs: str = "EPSG:32632") -> None:
        # Lanelet2 OSM files use lat/lon (WGS84), so we always project from the working CRS.
        self._transformer = Transformer.from_crs(source_crs, "EPSG:4326", always_xy=True)
        self._next_id = 1

    def export(self, elements: Iterable[MapElement], out_path: Path) -> Path:
        out_path = Path(out_path)
        # If the caller didn't include the .osm suffix, treat the path as a target directory
        # and write `hd_map.osm` inside. This matches how the runner passes per-exporter dirs.
        if out_path.suffix != self.extension:
            out_path.mkdir(parents=True, exist_ok=True)
            out_path = out_path / f"hd_map{self.extension}"
        else:
            out_path.parent.mkdir(parents=True, exist_ok=True)

        root = etree.Element("osm", version="0.6", generator="hd-map-pipeline")
        self._next_id = 1

        for el in elements:
            self._write_element(root, el)

        tree = etree.ElementTree(root)
        tree.write(str(out_path), pretty_print=True, xml_declaration=True, encoding="UTF-8")
        return out_path

    def _write_element(self, root: etree._Element, el: MapElement) -> None:
        geom = el.geometry
        tags = self._tags_for(el)

        if isinstance(geom, Point3D):
            node = self._make_node(root, geom.x, geom.y, geom.z)
            for k, v in tags.items():
                etree.SubElement(node, "tag", k=k, v=v)
        elif isinstance(geom, OrientedBox3D):
            node = self._make_node(root, geom.center.x, geom.center.y, geom.center.z)
            for k, v in tags.items():
                etree.SubElement(node, "tag", k=k, v=v)
            etree.SubElement(node, "tag", k="width", v=str(geom.width))
            etree.SubElement(node, "tag", k="height", v=str(geom.height))
            etree.SubElement(node, "tag", k="yaw", v=str(geom.yaw))
        elif isinstance(geom, (Polyline3D, Polygon3D)):
            node_ids = []
            for px, py, pz in geom.points:
                node_ids.append(self._make_node(root, float(px), float(py), float(pz)).get("id"))
            way = etree.SubElement(root, "way", id=str(self._next_id), version="1")
            self._next_id += 1
            for ref in node_ids:
                etree.SubElement(way, "nd", ref=ref)
            for k, v in tags.items():
                etree.SubElement(way, "tag", k=k, v=v)
        else:
            log.warning("Lanelet2Exporter: unsupported geometry type %s", type(geom).__name__)

    def _make_node(self, root: etree._Element, x: float, y: float, z: float) -> etree._Element:
        lon, lat = self._transformer.transform(x, y)
        node = etree.SubElement(
            root,
            "node",
            id=str(self._next_id),
            version="1",
            lat=f"{lat:.10f}",
            lon=f"{lon:.10f}",
        )
        etree.SubElement(node, "tag", k="ele", v=f"{z:.3f}")
        self._next_id += 1
        return node

    def _tags_for(self, el: MapElement) -> dict[str, str]:
        base = dict(_ELEMENT_TYPE_TAGS.get(el.element_type, {}))
        if not base:
            log.warning("Lanelet2Exporter: no mapping for ElementType.%s; emitting generic tag", el.element_type.name)
            base = {"hd_map_pipeline:type": el.element_type.value}
        base["hd_map_pipeline:confidence"] = f"{el.confidence:.4f}"
        for k, v in (el.attributes or {}).items():
            base[f"hd_map_pipeline:attr:{k}"] = str(v)
        return base


__all__ = ["Lanelet2Exporter"]
