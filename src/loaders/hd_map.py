"""Native reader for HD_Map/*.json — converts on-disk GT entries into ``MapElement`` objects.

Only used in training/eval mode. Production datasets do not have an ``HD_Map/`` directory.

Per-dataset class-name conventions are encoded in ``loaders/taxonomies/`` (one module per
dataset). Pass the matching ``HDMapTaxonomy`` to ``HDMap.from_directory(..., taxonomy=...)``
so the parser can normalize ``cls`` strings into our canonical ``kind`` keys and apply any
polygon-to-line conversions the dataset's storage choices require.
"""
from __future__ import annotations

import json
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
from loaders.taxonomies import DEFAULT_TAXONOMY, HDMapTaxonomy


# ---------------------------------------------------------------------------
# Per-file parsers — each returns a list[MapElement] for one HD_Map/*.json
# ---------------------------------------------------------------------------


def _attrs_excluding(entry: dict, geometry_keys: set[str]) -> dict:
    return {k: v for k, v in entry.items() if k not in geometry_keys and k not in {"type", "id"}}


def _make_element(
    entry: dict,
    element_type: ElementType,
    geometry,
    attrs: dict,
    taxonomy: HDMapTaxonomy,
) -> MapElement:
    src_id = entry.get("id")
    kwargs: dict = {"element_type": element_type, "geometry": geometry, "attributes": attrs}
    if src_id is not None:
        # Preserve source-file id as MapElement.element_id for traceability back to HD_Map/*.json.
        kwargs["element_id"] = str(src_id)
        attrs.setdefault("source_id", src_id)
    # Promote the dataset's ``cls`` field (after taxonomy normalization) to the canonical ``kind``
    # key so the per-class confidence router and per-class classifier heads can find it.
    kind = taxonomy.normalize_kind(entry.get("cls"))
    if kind is not None:
        attrs.setdefault("kind", kind)
    return MapElement(**kwargs)


def _parse_point_box(entry: dict, element_type: ElementType, taxonomy: HDMapTaxonomy) -> MapElement:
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
    return _make_element(entry, element_type, geom, attrs, taxonomy)


def _parse_polyline(entry: dict, element_type: ElementType, taxonomy: HDMapTaxonomy) -> MapElement:
    pts = np.asarray(entry["points_utm"], dtype=np.float64)
    geom = Polyline3D(points=pts, frame="utm")
    attrs = _attrs_excluding(entry, {"points_utm", "points_wgs"})
    return _make_element(entry, element_type, geom, attrs, taxonomy)


def _parse_polygon(entry: dict, element_type: ElementType, taxonomy: HDMapTaxonomy) -> MapElement:
    """Parse a polygon entry. Honors ``taxonomy.polygon_to_line_kinds`` — entries whose
    canonical kind is in that set are converted to a centerline polyline + emitted as
    ``MARKING_LINE`` so the line detector can share its features.
    """
    pts = np.asarray(entry["points_utm"], dtype=np.float64)
    canonical_kind = taxonomy.normalize_kind(entry.get("cls"))
    if canonical_kind in taxonomy.polygon_to_line_kinds:
        polyline, width = _polygon_to_centerline(pts)
        geom = Polyline3D(points=polyline, frame="utm")
        attrs = _attrs_excluding(entry, {"points_utm", "points_wgs"})
        attrs.setdefault("width_m", width)
        attrs.setdefault("source_polygon_utm", pts.tolist())
        return _make_element(entry, ElementType.MARKING_LINE, geom, attrs, taxonomy)
    geom = Polygon3D(points=pts, frame="utm")
    attrs = _attrs_excluding(entry, {"points_utm", "points_wgs"})
    return _make_element(entry, element_type, geom, attrs, taxonomy)


def _polygon_to_centerline(points: np.ndarray) -> tuple[np.ndarray, float]:
    """For thin elongated polygons (stop lines), return ``(centerline_polyline, width_m)``.

    PCA on the planar (x, y) vertices: major axis becomes the line direction; the polyline runs
    from min-projection to max-projection along it. The minor-axis spread becomes the line
    width. Z is averaged over the polygon vertices.
    """
    xy = points[:, :2]
    centroid = xy.mean(axis=0)
    centered = xy - centroid
    cov = centered.T @ centered
    _, eigvecs = np.linalg.eigh(cov)
    minor, major = eigvecs[:, 0], eigvecs[:, 1]
    proj_major = centered @ major
    proj_minor = centered @ minor
    p_start = centroid + proj_major.min() * major
    p_end = centroid + proj_major.max() * major
    width = float(proj_minor.max() - proj_minor.min())
    z = float(points[:, 2].mean())
    polyline = np.array([[p_start[0], p_start[1], z], [p_end[0], p_end[1], z]], dtype=np.float64)
    return polyline, width


def _parse_point(entry: dict, element_type: ElementType, taxonomy: HDMapTaxonomy) -> MapElement:
    geom = Point3D(x=entry["x_utm"], y=entry["y_utm"], z=entry["z_utm"], frame="utm")
    attrs = _attrs_excluding(entry, {"x_utm", "y_utm", "z_utm"})
    return _make_element(entry, element_type, geom, attrs, taxonomy)


def _parse_relation(entry: dict, taxonomy: HDMapTaxonomy) -> MapElement:
    # Relations have no geometry — encoded as a degenerate point at the origin with attrs.
    geom = Point3D(x=0.0, y=0.0, z=0.0, frame="utm")
    attrs = {k: v for k, v in entry.items() if k not in {"type", "id"}}
    return MapElement(element_type=ElementType.RELATION, geometry=geom, attributes=attrs)


# Each entry: filename → callable(entry, taxonomy) -> MapElement.
_FILE_PARSERS: dict[str, Callable[[dict, HDMapTaxonomy], MapElement]] = {
    "Signs.json": lambda e, t: _parse_point_box(e, ElementType.TRAFFIC_SIGN, t),
    "Lights.json": lambda e, t: _parse_point_box(e, ElementType.TRAFFIC_LIGHT, t),
    "Poles.json": lambda e, t: _parse_point(e, ElementType.POLE, t),
    "Curbs.json": lambda e, t: _parse_polyline(e, ElementType.CURB, t),
    "Lanes_Ordinary.json": lambda e, t: _parse_polyline(e, ElementType.LANE, t),
    "Lanes_Temporary.json": lambda e, t: _parse_polyline(e, ElementType.LANE, t),
    "Markings_Line.json": lambda e, t: _parse_polyline(e, ElementType.MARKING_LINE, t),
    "CS_Obstacles_Point.json": lambda e, t: _parse_point(e, ElementType.CONSTRUCTION_OBSTACLE, t),
    "CS_Obstacles_Line.json": lambda e, t: _parse_polyline(e, ElementType.CONSTRUCTION_OBSTACLE, t),
    "Construction_Sites.json": lambda e, t: _parse_polygon(e, ElementType.CONSTRUCTION_SITE, t),
    "Relations.json": lambda e, t: _parse_relation(e, t),
}

# All Markings_Polygon_*.json variants share the same parser; expand programmatically so adding
# a new variant (the schema grows over time) is a one-line list edit.
for _polygon_variant in ("Arrow", "Negation", "Ordinary", "Symbol", "Text"):
    _FILE_PARSERS[f"Markings_Polygon_{_polygon_variant}.json"] = (
        lambda e, t: _parse_polygon(e, ElementType.MARKING_POLYGON, t)
    )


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
    def from_directory(
        cls,
        hd_map_dir: Path | str,
        taxonomy: HDMapTaxonomy = DEFAULT_TAXONOMY,
        derive_lane_relations: bool = True,
    ) -> HDMap:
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
                el = parser(entry, taxonomy)
                env = _envelope_for(el)
                if env is None:
                    continue  # skip elements without spatial extent (Relations.json sign/light)
                elements.append(el)
                envelopes.append(env)

        if derive_lane_relations:
            for rel in _derive_lane_topology_relations(elements):
                env = _envelope_for(rel)
                if env is None:
                    continue
                elements.append(rel)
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
    """Shapely envelope for the spatial index. Relations and other zero-extent geometries → None."""
    geom = el.geometry
    if not hasattr(geom, "planar_envelope"):
        return None
    if isinstance(geom, Point3D) and geom.x == 0.0 and geom.y == 0.0 and geom.z == 0.0:
        return None  # the placeholder geometry used by un-located Relations.json entries
    x_min, y_min, x_max, y_max = geom.planar_envelope()
    return box(x_min, y_min, x_max, y_max)


def _derive_lane_topology_relations(elements: list[MapElement]) -> list[MapElement]:
    """Synthesize ``MapElement(RELATION)`` entries (successor / merge / split) from lane
    connectivity attributes (3DHD-style ``successors`` lists on each ``LANE``).

    Each emitted relation gets:
    - ``geometry``: ``Polyline3D`` from the predecessor lane's last vertex to the successor's
      first vertex — gives the spatial index a non-degenerate envelope so the relation makes
      it through the region query downstream.
    - ``attributes.relation_type``: ``"successor"`` / ``"split"`` / ``"merge"`` (cardinality-
      derived, not the dataset's ``connection_type`` string — kept dataset-agnostic).
    - ``attributes.endpoints_utm``: ``[[x_from, y_from], [x_to, y_to]]`` for the per-edge
      metric in :mod:`training.metrics`.

    Datasets without the ``successors`` attribute on lanes contribute no derived relations.
    """
    by_id: dict[object, MapElement] = {}
    for el in elements:
        if el.element_type is not ElementType.LANE:
            continue
        sid = el.attributes.get("source_id")
        if sid is None:
            continue
        by_id[sid] = el

    pred_counts: dict[object, int] = {}
    for el in by_id.values():
        for s in el.attributes.get("successors", []) or []:
            pred_counts[s] = pred_counts.get(s, 0) + 1

    relations: list[MapElement] = []
    for el in by_id.values():
        successors = el.attributes.get("successors") or []
        if not successors or not isinstance(el.geometry, Polyline3D):
            continue
        last_pt = el.geometry.points[-1]
        n_my_succs = len(successors)
        for s_id in successors:
            target = by_id.get(s_id)
            if target is None or not isinstance(target.geometry, Polyline3D):
                continue
            first_pt = target.geometry.points[0]
            n_target_preds = pred_counts.get(s_id, 1)
            relation_type = _classify_relation_type(n_my_succs, n_target_preds)
            edge_geom = Polyline3D(
                points=np.stack([last_pt, first_pt], axis=0).astype(np.float64),
                frame="utm",
            )
            relations.append(
                MapElement(
                    element_type=ElementType.RELATION,
                    geometry=edge_geom,
                    attributes={
                        "relation_type": relation_type,
                        "endpoints_utm": [
                            [float(last_pt[0]), float(last_pt[1])],
                            [float(first_pt[0]), float(first_pt[1])],
                        ],
                        "from_lane_id": el.attributes.get("source_id"),
                        "to_lane_id": s_id,
                    },
                )
            )
    return relations


def _classify_relation_type(n_my_successors: int, n_target_predecessors: int) -> str:
    """Cardinality-derived ``relation_type`` — split takes precedence over merge."""
    if n_my_successors > 1:
        return "split"
    if n_target_predecessors > 1:
        return "merge"
    return "successor"


__all__ = ["HDMap"]
