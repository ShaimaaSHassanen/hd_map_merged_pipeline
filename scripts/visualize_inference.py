#!/usr/bin/env python
"""Visualize inference outputs against the BEV image: queue.jsonl + hd_map.osm overlays.

Two layers per subplot:

- **Exported** (from ``<run>/export/lanelet2/hd_map.osm``) — solid lines, full-opacity. The
  high-confidence outputs that survived the router's export threshold and made it into the
  Lanelet2 map. For per-sample subplots these are clipped to the sample's BEV frustum
  (the OSM file is global; only geometry within ±BEV_HALF_EXTENT_M of ego shows up).
- **Queued** (from ``<run>/review/queue.jsonl``) — dashed lines, confidence-attenuated. The
  below-threshold outputs awaiting human review.

Examples:

  # Auto-pick first sample with queued elements:
  python scripts/visualize_inference.py outputs/run_001

  # Specific sample id (the ``source.sample_id`` field on a queued element):
  python scripts/visualize_inference.py outputs/run_001 --sample-id OP_1/001542

  # Grid of N samples (auto-pick from queue):
  python scripts/visualize_inference.py outputs/run_001 --grid 9

  # Skip BEV underlay (UTM-only scatter, multi-sample):
  python scripts/visualize_inference.py outputs/run_001 --no-bev

  # Save instead of show:
  python scripts/visualize_inference.py outputs/run_001 --out viz.png

The dataset config is read from ``--pipeline-config`` (default ``configs/pipeline.yaml``) so
the sample's BEV image can be loaded by key. Pass ``--no-bev`` to skip that — useful when the
dataset is unavailable on this machine.
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
import logging
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

import data.datasets  # noqa: F401  (registry side-effects)
from core.config import load_config
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from core.vrf import utm_to_vrf
from loaders.bev_image import (
    BEV_HALF_EXTENT_M, BEV_RESOLUTION_M, BEV_SIZE_PX,
    vrf_to_pixel as _bev_vrf_to_pixel,
)
from review.queue import ReviewQueue
from utils.logging import setup_logging

log = logging.getLogger(__name__)


# Color palette per element type. Keep stable across runs so eyeballs adapt.
_TYPE_COLORS: dict[ElementType, str] = {
    ElementType.MARKING_LINE: "#ffd54f",     # amber
    ElementType.MARKING_POLYGON: "#4fc3f7",  # cyan
    ElementType.CURB: "#aed581",             # lime
    ElementType.LANE: "#ba68c8",             # purple
    ElementType.RELATION: "#ef5350",         # red
    ElementType.TRAFFIC_SIGN: "#ff8a65",
    ElementType.TRAFFIC_LIGHT: "#fff176",
    ElementType.POLE: "#90a4ae",
    ElementType.CONSTRUCTION_OBSTACLE: "#a1887f",
    ElementType.CONSTRUCTION_SITE: "#a1887f",
}
_DEFAULT_COLOR = "#ffffff"


# Per-class colour palette — finer-grained than ``_TYPE_COLORS``. Looked up first by
# ``MapElement.attributes["kind"]``; falls back to the per-type colour above when no
# kind is set. Colours chosen to be distinguishable on the dark BEV underlay and to
# group related classes by hue (curbs in greens, lane markings in yellows / oranges,
# polygon markings in cyans / blues, lanes in purple).
_KIND_COLORS: dict[str, str] = {
    # Curbs (lime greens)
    "high_curb": "#aed581",
    "low_curb": "#7cb342",
    # Lane markings (warm yellows / oranges)
    "solid": "#ffd54f",
    "dashed": "#ffb74d",
    "stop_line": "#ff7043",
    # Lane centerlines (purple)
    "lane": "#ba68c8",
    # Polygon markings (cyans / blues / pinks)
    "pedestrian_crossing": "#4fc3f7",
    "chevron": "#26c6da",
    "bicycle_crossing": "#80deea",
    "arrow_left": "#9575cd",
    "arrow_right": "#7e57c2",
    "arrow_straight": "#5e35b1",
    "arrow_straight_left": "#673ab7",
    "arrow_straight_right": "#512da8",
    "arrow_deflection_left": "#9fa8da",
    "arrow_deflection_right": "#7986cb",
    "arrow_left_right": "#3949ab",
    "negation": "#ec407a",
    "symbol": "#ab47bc",
    "text": "#e91e63",
}


# Reverse of `src/export/lanelet2.py::_ELEMENT_TYPE_TAGS` — maps the OSM `type` tag back to
# the originating ElementType so the visualizer can re-key exported elements by colour.
# Subtype is consulted only to disambiguate `line_thin` (lane centerline vs marking line).
_OSM_TYPE_TO_ELEMENT: dict[str, ElementType] = {
    "line_thin": ElementType.MARKING_LINE,
    "road_marking": ElementType.MARKING_POLYGON,
    "curbstone": ElementType.CURB,
    "traffic_sign": ElementType.TRAFFIC_SIGN,
    "traffic_light": ElementType.TRAFFIC_LIGHT,
    "pole": ElementType.POLE,
    "construction_obstacle": ElementType.CONSTRUCTION_OBSTACLE,
    "construction_zone": ElementType.CONSTRUCTION_SITE,
    "relation": ElementType.RELATION,
}


def _color_for_element(el: MapElement) -> str:
    """Colour for one ``MapElement`` — prefers per-kind colour, falls back to per-type.

    Lookup precedence: ``_KIND_COLORS[el.attributes["kind"]]`` → ``_TYPE_COLORS[el.element_type]``
    → ``_DEFAULT_COLOR``. So an element with no ``kind`` set still gets a sensible
    colour from its ``element_type`` (matching the legacy single-colour-per-type
    behaviour).
    """
    kind = (el.attributes or {}).get("kind")
    if kind and kind in _KIND_COLORS:
        return _KIND_COLORS[kind]
    return _TYPE_COLORS.get(el.element_type, _DEFAULT_COLOR)


def vrf_to_pixel(vrf_xy: np.ndarray) -> np.ndarray:
    """Re-export of :func:`loaders.bev_image.vrf_to_pixel` — kept here so the script's
    test (`tests/scripts/test_visualize_inference.py`) and the head's GT rasterization
    (`heads/unified_seg.py`) call the same canonical implementation.
    """
    return _bev_vrf_to_pixel(vrf_xy)


def _load_osm_elements(osm_path: Path, *, source_crs: str = "EPSG:32632") -> list[MapElement]:
    """Parse a Lanelet2 OSM-XML export into ``MapElement`` objects in UTM coordinates.

    Inverse of :class:`export.lanelet2.Lanelet2Exporter`: walks the XML, resolves each
    ``<way>``'s node refs back to lat/lon, projects WGS84 → UTM via the same source CRS
    the exporter used, and re-keys the OSM ``type`` tag back to :class:`ElementType` via
    :data:`_OSM_TYPE_TO_ELEMENT`. ``hd_map_pipeline:attr:*`` and ``…:confidence`` tags
    round-trip into ``MapElement.attributes`` and ``.confidence`` respectively.

    Returns an empty list when the file is missing or contains no ways. Each emitted
    element carries ``SourceInfo(head="lanelet2_export")`` so the rendering layer can
    distinguish exported geometry from review-queued geometry.
    """
    if not osm_path.exists():
        return []
    from lxml import etree
    from pyproj import Transformer

    tree = etree.parse(str(osm_path))
    root = tree.getroot()
    nodes: dict[str, tuple[float, float]] = {}
    for node in root.iter("node"):
        nid = node.get("id")
        try:
            lat = float(node.get("lat"))
            lon = float(node.get("lon"))
        except (TypeError, ValueError):
            continue
        nodes[nid] = (lat, lon)
    if not nodes:
        return []
    to_utm = Transformer.from_crs("EPSG:4326", source_crs, always_xy=True)
    elements: list[MapElement] = []
    for way in root.iter("way"):
        ref_ids = [nd.get("ref") for nd in way.iter("nd")]
        latlons = [nodes[r] for r in ref_ids if r in nodes]
        if len(latlons) < 2:
            continue
        tags = {t.get("k"): t.get("v") for t in way.iter("tag")}
        osm_type = tags.get("type", "")
        element_type = _OSM_TYPE_TO_ELEMENT.get(osm_type)
        if element_type is None:
            continue
        # `line_thin` doubles as both lane centerlines and marking lines — disambiguate via subtype.
        if osm_type == "line_thin" and tags.get("subtype") == "lane_centerline":
            element_type = ElementType.LANE
        # WGS84 → UTM xy; z stays 0 (the exporter writes ele=0 by default).
        utm_xy = np.array([to_utm.transform(lon, lat) for lat, lon in latlons], dtype=np.float64)
        utm_xyz = np.column_stack([utm_xy, np.zeros(len(utm_xy))])
        attributes: dict = {k.removeprefix("hd_map_pipeline:attr:"): v for k, v in tags.items()
                            if k.startswith("hd_map_pipeline:attr:")}
        try:
            confidence = float(tags.get("hd_map_pipeline:confidence", "0.0"))
        except ValueError:
            confidence = 0.0
        # The exporter emits all closed shapes as ways too — distinguish by whether first/last
        # node refs match (closed → polygon, otherwise polyline).
        is_closed = len(ref_ids) >= 4 and ref_ids[0] == ref_ids[-1]
        geom = Polygon3D(points=utm_xyz[:-1] if is_closed else utm_xyz) if is_closed else Polyline3D(points=utm_xyz)
        elements.append(MapElement(
            element_type=element_type,
            geometry=geom,
            attributes=attributes,
            confidence=confidence,
            source=SourceInfo(branch="", head="lanelet2_export", sample_id=""),
        ))
    return elements


def _clip_to_sample_frustum(elements: list[MapElement], pose) -> list[MapElement]:
    """Filter ``elements`` to those with at least one vertex within the BEV crop of ``pose``.

    Exported elements are global (no per-sample id) — when rendering a single sample's BEV,
    only the geometry that actually falls inside that sample's ±BEV_HALF_EXTENT_M frustum is
    relevant. Anything else clutters the plot or projects off-axes.
    """
    if pose is None:
        return elements
    out: list[MapElement] = []
    for el in elements:
        geom = el.geometry
        if not isinstance(geom, (Polyline3D, Polygon3D)):
            continue
        if geom.points.shape[0] == 0:
            continue
        vrf = utm_to_vrf(geom.points, pose.x_utm, pose.y_utm, pose.yaw_deg)
        in_frustum = (np.abs(vrf[:, 0]) <= BEV_HALF_EXTENT_M) & (np.abs(vrf[:, 1]) <= BEV_HALF_EXTENT_M)
        if in_frustum.any():
            out.append(el)
    return out


def _group_by_sample(elements: Iterable[MapElement]) -> dict[str, list[MapElement]]:
    """Group a stream of MapElements by their ``source.sample_id``.

    Elements without a sample id are bucketed under the empty string so the global UTM
    plot path can still pick them up.
    """
    out: dict[str, list[MapElement]] = defaultdict(list)
    for el in elements:
        sample_id = el.source.sample_id if el.source is not None else ""
        out[sample_id or ""].append(el)
    return out


def _draw_element_on_axes(
    ax,
    el: MapElement,
    *,
    pose=None,
    in_pixels: bool,
    style: str = "-",
    base_alpha: float | None = None,
) -> None:
    """Draw a single MapElement onto the given matplotlib axes.

    ``in_pixels=True`` projects geometry to BEV pixel coordinates (UTM → VRF → pixel using
    ``pose``); ``in_pixels=False`` plots in raw UTM xy. ``style`` is a matplotlib linestyle;
    ``base_alpha`` overrides the per-confidence alpha (used for exported / GT layers).
    """
    geom = el.geometry
    if not isinstance(geom, (Polyline3D, Polygon3D)):
        return  # Point3D / OrientedBox3D not currently rendered — heads in scope emit polylines/polygons
    pts_utm = geom.points
    if pts_utm.shape[0] == 0:
        return
    if in_pixels:
        if pose is None:
            return
        pts_vrf = utm_to_vrf(pts_utm, pose.x_utm, pose.y_utm, pose.yaw_deg)
        pts = vrf_to_pixel(pts_vrf[:, :2])
    else:
        pts = pts_utm[:, :2]
    if isinstance(geom, Polygon3D):
        # Close the polygon so the patch reads as a closed shape.
        pts = np.vstack([pts, pts[:1]])
    color = _color_for_element(el)
    confidence = el.confidence if el.confidence is not None else 0.5
    alpha = base_alpha if base_alpha is not None else max(0.2, min(1.0, confidence + 0.1))
    ax.plot(pts[:, 0], pts[:, 1], color=color, linestyle=style, alpha=alpha, linewidth=1.5)


def _build_legend(ax, present_kinds: set[str]) -> None:
    """Attach a legend listing only the per-class kinds actually drawn.

    ``present_kinds`` are :attr:`MapElement.attributes`'s ``kind`` value (or, when
    a kind isn't set, the element type's ``.value`` as a fallback so legacy elements
    still get a legend entry).
    """
    handles = [
        Line2D([0], [0], color=_KIND_COLORS.get(k, _DEFAULT_COLOR), lw=2.0, label=k)
        for k in sorted(present_kinds)
    ]
    if handles:
        ax.legend(handles=handles, loc="lower right", framealpha=0.7, fontsize=7)


def _kind_label(el: MapElement) -> str:
    """The legend key for one element — its ``kind`` if set, otherwise the type value."""
    return (el.attributes or {}).get("kind") or el.element_type.value


def _render_sample(
    ax,
    sample_id: str,
    queued_elements: list[MapElement],
    *,
    bev_image: np.ndarray | None,
    pose,
    exported_elements: list[MapElement] | None = None,
) -> None:
    """Render one sample subplot: BEV underlay + per-element overlays + title.

    Two overlay layers: ``exported_elements`` (the lanelet2 / OSM map output, drawn solid
    and full-opacity — these are the high-confidence outputs that survived the router's
    export threshold) and ``queued_elements`` (the review-queue.jsonl entries, drawn
    dashed and confidence-attenuated — below the export threshold, awaiting review).

    The title carries the maximum element-vertex distance from the ego pose (in metres) — a
    quick "is the model producing realistic-scale geometry?" sanity check. A degenerate
    head whose geometry decoder hasn't learned scale yet will produce sub-metre extents,
    visible immediately as a tiny number next to the sample id.
    """
    exported_elements = exported_elements or []
    if bev_image is not None:
        # Display the intensity (red) channel only as grayscale. The 3-channel composite
        # (intensity / max-z / min-z) blends into mush and obscures lane markings; the
        # intensity channel alone is what the eye actually needs to identify ground features.
        intensity = bev_image[..., 0] if bev_image.ndim == 3 else bev_image
        ax.imshow(intensity, cmap="gray", origin="upper")
        ax.set_xlim(0, BEV_SIZE_PX)
        ax.set_ylim(BEV_SIZE_PX, 0)  # invert so row=0 is top (matches image)
        ax.set_xlabel(f"col (px) — ±{BEV_HALF_EXTENT_M:.1f} m left/right")
        ax.set_ylabel(f"row (px) — ±{BEV_HALF_EXTENT_M:.1f} m fwd/back")
    else:
        ax.set_xlabel("UTM x (m)")
        ax.set_ylabel("UTM y (m)")
        ax.set_aspect("equal")
    in_pixels = bev_image is not None
    present_kinds: set[str] = set()
    for el in exported_elements:
        _draw_element_on_axes(ax, el, pose=pose, in_pixels=in_pixels, style="-", base_alpha=1.0)
        present_kinds.add(_kind_label(el))
    for el in queued_elements:
        _draw_element_on_axes(ax, el, pose=pose, in_pixels=in_pixels, style="--")
        present_kinds.add(_kind_label(el))
    if in_pixels:
        center = BEV_SIZE_PX / 2.0
        ax.plot(center, center, marker="x", color="red", markersize=10, markeredgewidth=2)
    _build_legend(ax, present_kinds)
    all_elements = exported_elements + queued_elements
    max_extent_m = _max_distance_from_ego_m(all_elements, pose) if pose is not None else None
    extent_str = f", max_ext={max_extent_m:.2f} m" if max_extent_m is not None else ""
    counts = f"{len(exported_elements)} exp + {len(queued_elements)} q"
    ax.set_title(f"{sample_id}  ({counts}{extent_str})", fontsize=9)


def _max_distance_from_ego_m(elements: list[MapElement], pose) -> float | None:
    """Return the largest VRF-distance-from-origin over every vertex of every element.

    Returns ``None`` when no element has a polyline / polygon geometry. Used as a sanity
    metric in the per-sample title so a degenerate head (sub-metre extents) is instantly
    visible without zooming.
    """
    max_d = 0.0
    found_any = False
    for el in elements:
        geom = el.geometry
        if not isinstance(geom, (Polyline3D, Polygon3D)):
            continue
        if geom.points.shape[0] == 0:
            continue
        vrf = utm_to_vrf(geom.points, pose.x_utm, pose.y_utm, pose.yaw_deg)
        d = float(np.linalg.norm(vrf[:, :2], axis=1).max())
        max_d = max(max_d, d)
        found_any = True
    return max_d if found_any else None


def _render_global(
    ax,
    queued_elements: list[MapElement],
    *,
    exported_elements: list[MapElement] | None = None,
) -> None:
    """Render a multi-sample UTM scatter — no BEV underlay, all geometries in raw UTM xy.

    Exported elements (from the OSM export) are drawn solid + full-opacity; queued
    elements (review-queue.jsonl) are drawn dashed + confidence-attenuated.
    """
    exported_elements = exported_elements or []
    present_kinds: set[str] = set()
    for el in exported_elements:
        _draw_element_on_axes(ax, el, in_pixels=False, style="-", base_alpha=1.0)
        present_kinds.add(_kind_label(el))
    for el in queued_elements:
        _draw_element_on_axes(ax, el, in_pixels=False, style="--")
        present_kinds.add(_kind_label(el))
    ax.set_aspect("equal")
    ax.set_xlabel("UTM x (m)")
    ax.set_ylabel("UTM y (m)")
    ax.grid(True, alpha=0.3)
    _build_legend(ax, present_kinds)
    ax.set_title(f"global UTM — {len(exported_elements)} exported + {len(queued_elements)} queued")


def _load_dataset_index(pipeline_cfg_path: Path):
    """Load the dataset declared in pipeline.yaml and return a (lookup, all_keys) pair.

    Returns ``(None, [])`` when the dataset can't be constructed (e.g. data root missing on
    this machine) so the caller can fall back to ``--no-bev`` rendering. The full
    ``key → index`` map is built up-front; cost is one dict comprehension over the
    dataset's pose list.

    ``all_keys`` is the dataset's full sample-id list in load order — used when the review
    queue is empty (e.g. every emitted element met the export threshold) and the visualizer
    still needs sample ids to render against.
    """
    from data.datasets.base import dataset_from_config

    try:
        cfg = load_config(pipeline_cfg_path)
        dataset = dataset_from_config(cfg["dataset"])
    except Exception as e:
        log.warning("could not load dataset from %s: %s — falling back to no-BEV mode", pipeline_cfg_path, e)
        return None, []

    poses = getattr(dataset, "_poses", None)
    if poses is None:
        log.warning("dataset has no ``_poses`` index — falling back to no-BEV mode")
        return None, []
    key_to_index: dict[str, int] = {pose.key: i for i, pose in enumerate(poses)}
    all_keys = [pose.key for pose in poses]

    def lookup(sample_id: str):
        idx = key_to_index.get(sample_id)
        if idx is None:
            return None
        return dataset[idx]

    return lookup, all_keys


def _pick_sample_ids(
    grouped: dict[str, list[MapElement]],
    requested: str | None,
    grid: int,
    *,
    fallback_keys: list[str] | None = None,
) -> list[str]:
    """Decide which sample ids to render based on CLI flags.

    Prefer queue-keyed sample ids (those bear element overlays out of the box); when the
    queue is empty (every emission met the export threshold and went straight to the OSM
    map, leaving review/queue.jsonl empty) and ``fallback_keys`` is supplied, fall back
    to the dataset's first ``grid`` keys so the user still sees BEV underlays + clipped
    exported overlays.
    """
    if requested is not None:
        if requested not in grouped and requested not in (fallback_keys or []):
            raise SystemExit(
                f"sample id {requested!r} not found in queue.jsonl or dataset. "
                f"Available (first 10 in queue): {list(grouped)[:10]}"
            )
        return [requested]
    candidates = [s for s in grouped if s]  # drop the "" bucket
    if not candidates and fallback_keys:
        candidates = list(fallback_keys)
    n = max(1, grid)
    return candidates[:n]


def _figsize_for(n: int) -> tuple[float, float]:
    cols = math.ceil(math.sqrt(n))
    rows = math.ceil(n / cols)
    return (5.0 * cols, 5.0 * rows)


def _stitch_global_bev(
    lookup, all_keys: list[str], *, max_samples: int | None = None,
    resolution_m: float = 0.05,
) -> tuple[np.ndarray, tuple[float, float, float, float]] | None:
    """Stitch every sample's BEV intensity channel into one global UTM raster.

    Reuses :class:`aggregation.RasterAccumulator`'s splat machinery, but with a single
    "bev" pseudo-class instead of the unified-seg head's per-class output. Returns
    ``(stitched (H, W) uint8, (x_min_utm, y_min_utm, x_max_utm, y_max_utm))`` or
    ``None`` when no samples could be loaded.

    For Corniche (~5 km × 30 m of road area), the stitched canvas is ~150 k m² × 400
    cells/m² ≈ 60M cells = ~60 MB at uint8 — fits in RAM. For 300 km we'd need tile-
    based streaming (TODO; not in this implementation).
    """
    from aggregation import RasterAccumulator, TileGrid
    from data.sample import Sample
    from loaders.bev_image import BEV_HALF_EXTENT_M

    keys_to_use = all_keys if max_samples is None else all_keys[:max_samples]
    if not keys_to_use:
        return None
    samples: list[Sample] = []
    for key in keys_to_use:
        s = lookup(key)
        if s is None or s.bev_image is None:
            continue
        samples.append(s)
    if not samples:
        return None

    margin = BEV_HALF_EXTENT_M * 1.5
    x_min = min(s.sample_pose.x_utm for s in samples) - margin
    y_min = min(s.sample_pose.y_utm for s in samples) - margin
    x_max = max(s.sample_pose.x_utm for s in samples) + margin
    y_max = max(s.sample_pose.y_utm for s in samples) + margin
    grid = TileGrid.from_utm_extent(
        x_min, y_min, x_max, y_max,
        tile_size_m=max(x_max - x_min, y_max - y_min),  # one giant tile — keeps things simple
        halo_m=0.0, resolution_m=resolution_m,
    )
    acc = RasterAccumulator(grid, classes=["bev"])
    for s in samples:
        # Use only the intensity (red) channel of the BEV — same as `_render_sample`.
        intensity = s.bev_image[..., 0] if s.bev_image.ndim == 3 else s.bev_image
        normalised = intensity.astype(np.float32) / 255.0
        acc.add_sample(s, {"bev": normalised})

    # One tile total → fetch its raster directly.
    tile_idx, raster = next(iter(acc.tiles_with_data()))
    bev_canvas = (raster[0] * 255.0).clip(0, 255).astype(np.uint8)
    log.info("stitched %d samples into %dx%d global BEV", len(samples), bev_canvas.shape[1], bev_canvas.shape[0])
    return bev_canvas, (grid.processing_extent(tile_idx))


def _render_global_stitched(
    ax,
    bev_canvas: np.ndarray,
    canvas_extent_utm: tuple[float, float, float, float],
    elements: list[MapElement],
) -> None:
    """Render the stitched-BEV underlay with all aggregated/exported MapElements drawn on top.

    Element coords are projected from UTM into the canvas's pixel space using the same
    arithmetic the per-sample renderer would use, just on the canvas extent rather than a
    sample's local BEV.
    """
    x_min, y_min, x_max, y_max = canvas_extent_utm
    H, W = bev_canvas.shape[:2]
    ax.imshow(bev_canvas, cmap="gray", origin="upper", extent=(x_min, x_max, y_min, y_max))
    present_kinds: set[str] = set()
    for el in elements:
        geom = el.geometry
        if not isinstance(geom, (Polyline3D, Polygon3D)):
            continue
        if geom.points.shape[0] == 0:
            continue
        pts = geom.points[:, :2]
        if isinstance(geom, Polygon3D):
            pts = np.vstack([pts, pts[:1]])
        color = _color_for_element(el)
        confidence = el.confidence if el.confidence is not None else 0.5
        alpha = max(0.4, min(1.0, confidence + 0.2))
        ax.plot(pts[:, 0], pts[:, 1], color=color, linestyle="-", alpha=alpha, linewidth=1.0)
        present_kinds.add(_kind_label(el))
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_aspect("equal")
    ax.set_xlabel("UTM x (m)")
    ax.set_ylabel("UTM y (m)")
    ax.set_title(f"global stitched BEV — {len(elements)} elements")
    _build_legend(ax, present_kinds)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path, help="Inference output directory (contains review/queue.jsonl)")
    parser.add_argument("--sample-id", default=None, help="Render this exact sample id (overrides --grid)")
    parser.add_argument("--grid", type=int, default=1, help="Render this many samples in a grid (default: 1)")
    parser.add_argument("--no-bev", action="store_true", help="Skip the dataset; render UTM xy only (single global plot)")
    parser.add_argument("--global-bev", action="store_true",
                        help="Stitch every sample's BEV intensity channel into one canvas + draw all aggregated "
                             "MapElements on top. Single panel, no per-sample subplots. Useful for end-to-end map review.")
    parser.add_argument("--global-bev-max-samples", type=int, default=None,
                        help="Cap the number of samples stitched in --global-bev (default: all)")
    parser.add_argument("--pipeline-config", type=Path, default=Path("configs/pipeline.yaml"))
    parser.add_argument("--out", type=Path, default=None, help="Save the figure to this path instead of showing it")
    args = parser.parse_args()

    setup_logging()

    queue_path = args.run_dir / "review" / "queue.jsonl"
    if not queue_path.exists():
        raise SystemExit(f"no queue.jsonl at {queue_path} — did inference produce review elements?")

    queued = list(ReviewQueue(queue_path))
    log.info("loaded %d elements from %s", len(queued), queue_path)

    osm_path = args.run_dir / "export" / "lanelet2" / "hd_map.osm"
    exported = _load_osm_elements(osm_path)
    if exported:
        log.info("loaded %d elements from %s", len(exported), osm_path)
    elif osm_path.exists():
        log.info("no recognised ways in %s", osm_path)
    else:
        log.info("no OSM export at %s — rendering queue.jsonl only", osm_path)

    if args.global_bev:
        lookup, all_keys = _load_dataset_index(args.pipeline_config)
        if lookup is None:
            raise SystemExit("--global-bev requires a working dataset; pipeline.yaml load failed")
        stitched = _stitch_global_bev(
            lookup, all_keys, max_samples=args.global_bev_max_samples,
        )
        if stitched is None:
            raise SystemExit("--global-bev: no samples could be loaded")
        bev_canvas, canvas_extent = stitched
        all_elements = (exported or []) + queued
        fig, ax = plt.subplots(figsize=(16, 16))
        _render_global_stitched(ax, bev_canvas, canvas_extent, all_elements)
    elif args.no_bev:
        fig, ax = plt.subplots(figsize=(10, 10))
        _render_global(ax, queued, exported_elements=exported)
    else:
        grouped = _group_by_sample(queued)
        lookup, all_keys = _load_dataset_index(args.pipeline_config)
        sample_ids = _pick_sample_ids(grouped, args.sample_id, args.grid, fallback_keys=all_keys)
        if lookup is None:
            log.warning("dataset unavailable — falling back to --no-bev")
            fig, ax = plt.subplots(figsize=(10, 10))
            _render_global(ax, queued, exported_elements=exported)
        elif not sample_ids:
            log.warning("no sample ids to render (empty queue + empty dataset) — falling back to --no-bev")
            fig, ax = plt.subplots(figsize=(10, 10))
            _render_global(ax, queued, exported_elements=exported)
        else:
            n = len(sample_ids)
            cols = math.ceil(math.sqrt(n))
            rows = math.ceil(n / cols)
            fig, axes = plt.subplots(rows, cols, figsize=_figsize_for(n), squeeze=False)
            for i, sample_id in enumerate(sample_ids):
                ax = axes[i // cols][i % cols]
                sample = lookup(sample_id)
                if sample is None:
                    log.warning("sample id %s not found in dataset", sample_id)
                    bev = None
                    pose = None
                else:
                    bev = sample.bev_image
                    pose = sample.sample_pose
                _render_sample(
                    ax,
                    sample_id,
                    grouped.get(sample_id, []),
                    bev_image=bev,
                    pose=pose,
                    exported_elements=_clip_to_sample_frustum(exported, pose),
                )
            for j in range(n, rows * cols):
                axes[j // cols][j % cols].axis("off")

    fig.tight_layout()
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(args.out, dpi=120, bbox_inches="tight")
        log.info("wrote %s", args.out)
    else:
        plt.show()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
