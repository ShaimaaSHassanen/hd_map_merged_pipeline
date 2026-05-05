"""Native reader for HD_Map/*.json — converts on-disk GT entries into ``MapElement`` objects.

Only used in training/eval mode. Production datasets do not have an ``HD_Map/`` directory.

The on-disk schema mirrors the 3DHD CityScenes documentation. Each file holds a JSON list of
entries; the keys depend on the element type (point / line / polygon). A small dispatch table
maps file names to type-specific parsers.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Callable

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.strtree import STRtree

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import (
    BBox2D,
    OrientedBox3D,
    Point3D,
    Polygon3D,
    Polyline3D,
)


# ---------------------------------------------------------------------------
# Per-file parsers — each returns a list[MapElement] for one HD_Map/*.json
# ---------------------------------------------------------------------------


def _attrs_excluding(entry: dict, geometry_keys: set[str]) -> dict:
    return {k: v for k, v in entry.items() if k not in geometry_keys and k not in {"type", "id"}}


def _make_element(entry: dict, element_type: ElementType, geometry, attrs: dict) -> MapElement:
    src_id = entry.get("id")
    kwargs: dict = {"element_type": element_type, "geometry": geometry, "attributes": attrs}
    if src_id is not None:
        # Preserve source-file id as MapElement.element_id for traceability back to HD_Map/*.json.
        kwargs["element_id"] = str(src_id)
        attrs.setdefault("source_id", src_id)
    return MapElement(**kwargs)


def _parse_point_box(entry: dict, element_type: ElementType) -> MapElement:
    center = Point3D(x=entry["x_utm"], y=entry["y_utm"], z=entry["z_utm"], frame="utm")
    yaw_deg = entry.get("yaw_utm", 0.0)
    geom = OrientedBox3D(
        center=center,
        width=float(entry.get("width", 0.0)),
        height=float(entry.get("height", 0.0)),
        depth=float(entry.get("depth", 0.1)),
        yaw=float(np.deg2rad(yaw_deg)),
    )
    attrs = _attrs_excluding(entry, {"x_utm", "y_utm", "z_utm", "yaw_utm", "width", "height", "depth"})
    return _make_element(entry, element_type, geom, attrs)


def _parse_polyline(entry: dict, element_type: ElementType) -> MapElement:
    pts = np.asarray(entry["points_utm"], dtype=np.float64)
    geom = Polyline3D(points=pts, frame="utm")
    attrs = _attrs_excluding(entry, {"points_utm", "points_wgs"})
    return _make_element(entry, element_type, geom, attrs)


def _parse_polygon(entry: dict, element_type: ElementType) -> MapElement:
    pts = np.asarray(entry["points_utm"], dtype=np.float64)
    geom = Polygon3D(points=pts, frame="utm")
    attrs = _attrs_excluding(entry, {"points_utm", "points_wgs"})
    return _make_element(entry, element_type, geom, attrs)


def _parse_point(entry: dict, element_type: ElementType) -> MapElement:
    geom = Point3D(x=entry["x_utm"], y=entry["y_utm"], z=entry["z_utm"], frame="utm")
    attrs = _attrs_excluding(entry, {"x_utm", "y_utm", "z_utm"})
    return _make_element(entry, element_type, geom, attrs)


_FILE_PARSERS: dict[str, Callable[[dict], MapElement]] = {
    "Signs.json": lambda e: _parse_point_box(e, ElementType.TRAFFIC_SIGN),
    "Lights.json": lambda e: _parse_point_box(e, ElementType.TRAFFIC_LIGHT),
    "Poles.json": lambda e: _parse_point(e, ElementType.POLE),
    "Curbs.json": lambda e: _parse_polyline(e, ElementType.CURB),
    "Lanes_Ordinary.json": lambda e: _parse_polyline(e, ElementType.LANE),
    "Lanes_Temporary.json": lambda e: _parse_polyline(e, ElementType.LANE),
    "Markings_Line.json": lambda e: _parse_polyline(e, ElementType.LANE_MARKING),
    "Markings_Polygon_Arrow.json": lambda e: _parse_polygon(e, ElementType.MARKING_POLYGON),
    "Markings_Polygon_Negation.json": lambda e: _parse_polygon(e, ElementType.MARKING_POLYGON),
    "Markings_Polygon_Ordinary.json": lambda e: _parse_polygon(e, ElementType.MARKING_POLYGON),
    "Markings_Polygon_Symbol.json": lambda e: _parse_polygon(e, ElementType.MARKING_POLYGON),
    "Markings_Polygon_Text.json": lambda e: _parse_polygon(e, ElementType.MARKING_POLYGON),
    "CS_Obstacles_Point.json": lambda e: _parse_point(e, ElementType.CONSTRUCTION_OBSTACLE),
    "CS_Obstacles_Line.json": lambda e: _parse_polyline(e, ElementType.CONSTRUCTION_OBSTACLE),
    "Construction_Sites.json": lambda e: _parse_polygon(e, ElementType.CONSTRUCTION_SITE),
    "Relations.json": lambda e: _parse_relation(e),
}


def _parse_relation(entry: dict) -> MapElement:
    # Relations have no geometry — encoded as a degenerate point at the origin with attrs.
    geom = Point3D(x=0.0, y=0.0, z=0.0, frame="utm")
    attrs = {k: v for k, v in entry.items() if k not in {"type", "id"}}
    return MapElement(element_type=ElementType.RELATION, geometry=geom, attributes=attrs)


# ---------------------------------------------------------------------------
# HDMap reader
# ---------------------------------------------------------------------------


class HDMap:
    """Loaded HD_Map directory with a spatial index for region queries."""

    def __init__(self, elements: list[MapElement], envelopes: list[Polygon]) -> None:
        self.elements = elements
        self._tree: STRtree | None = STRtree(envelopes) if envelopes else None
        self._envelopes = envelopes

    @classmethod
    def from_directory(cls, hd_map_dir: Path | str) -> HDMap:
        hd_map_dir = Path(hd_map_dir)
        elements: list[MapElement] = []
        envelopes: list[Polygon] = []

        for fname, parser in _FILE_PARSERS.items():
            fpath = hd_map_dir / fname
            if not fpath.exists():
                continue
            with fpath.open("r", encoding="utf-8") as fp:
                raw = json.load(fp)
            for entry in raw:
                el = parser(entry)
                env = _envelope_for(el)
                if env is None:
                    continue  # skip elements without spatial extent (relations)
                elements.append(el)
                envelopes.append(env)

        return cls(elements, envelopes)

    def read_in_region(self, bbox: BBox2D) -> list[MapElement]:
        """Return elements whose envelope intersects the given UTM bbox."""
        if self._tree is None:
            return []
        query = box(bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max)
        idxs = self._tree.query(query)
        out: list[MapElement] = []
        for i in idxs:
            if self._envelopes[int(i)].intersects(query):
                out.append(self.elements[int(i)])
        return out

    def __len__(self) -> int:
        return len(self.elements)


def _envelope_for(el: MapElement) -> Polygon | None:
    geom = el.geometry
    if isinstance(geom, Point3D):
        return Point(geom.x, geom.y).buffer(0.5).envelope
    if isinstance(geom, OrientedBox3D):
        c = geom.center
        r = max(geom.width, geom.depth) / 2 + 0.1
        return Point(c.x, c.y).buffer(r).envelope
    if isinstance(geom, (Polyline3D, Polygon3D)):
        pts = geom.points[:, :2]
        x_min, y_min = pts.min(axis=0)
        x_max, y_max = pts.max(axis=0)
        if x_min == x_max:
            x_max += 1e-3
        if y_min == y_max:
            y_max += 1e-3
        return box(float(x_min), float(y_min), float(x_max), float(y_max))
    return None


__all__ = ["HDMap"]
