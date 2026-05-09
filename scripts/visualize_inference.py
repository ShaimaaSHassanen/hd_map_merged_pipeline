#!/usr/bin/env python
"""Visualize inference outputs against the BEV image: queue.jsonl + hd_map.osm overlays.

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
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from core.vrf import utm_to_vrf
from loaders.bev_image import BEV_HALF_EXTENT_M, BEV_RESOLUTION_M, BEV_SIZE_PX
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


def _color_for(element_type: ElementType) -> str:
    return _TYPE_COLORS.get(element_type, _DEFAULT_COLOR)


def vrf_to_pixel(vrf_xy: np.ndarray) -> np.ndarray:
    """Project ``(N, 2)`` vehicle-frame xy in meters to ``(N, 2)`` BEV pixel ``(col, row)``.

    Convention: BEV is ``BEV_SIZE_PX``² with ego at the center; vehicle heading points up
    in the image. VRF +x (forward) → decreasing row; VRF +y (left) → decreasing col.
    Mirror of :mod:`data.transforms.bev_project`'s point-cloud rasterization at lines 45-46
    — keep the two in sync if either changes.
    """
    center = BEV_SIZE_PX / 2.0
    cols = center - vrf_xy[:, 1] / BEV_RESOLUTION_M
    rows = center - vrf_xy[:, 0] / BEV_RESOLUTION_M
    return np.stack([cols, rows], axis=1)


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
    color = _color_for(el.element_type)
    confidence = el.confidence if el.confidence is not None else 0.5
    alpha = base_alpha if base_alpha is not None else max(0.2, min(1.0, confidence + 0.1))
    ax.plot(pts[:, 0], pts[:, 1], color=color, linestyle=style, alpha=alpha, linewidth=1.5)


def _build_legend(ax, present_types: set[ElementType]) -> None:
    """Attach a legend listing only the element types actually drawn."""
    handles = [
        Line2D([0], [0], color=_color_for(t), lw=2.0, label=t.value)
        for t in sorted(present_types, key=lambda t: t.value)
    ]
    if handles:
        ax.legend(handles=handles, loc="lower right", framealpha=0.7, fontsize=8)


def _render_sample(
    ax,
    sample_id: str,
    elements: list[MapElement],
    *,
    bev_image: np.ndarray | None,
    pose,
) -> None:
    """Render one sample subplot: BEV underlay + per-element overlays + title.

    The title carries the maximum element-vertex distance from the ego pose (in metres) — a
    quick "is the model producing realistic-scale geometry?" sanity check. A degenerate
    head whose geometry decoder hasn't learned scale yet will produce sub-metre extents,
    visible immediately as a tiny number next to the sample id.
    """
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
    present_types: set[ElementType] = set()
    for el in elements:
        _draw_element_on_axes(ax, el, pose=pose, in_pixels=in_pixels, style="-")
        present_types.add(el.element_type)
    if in_pixels:
        center = BEV_SIZE_PX / 2.0
        ax.plot(center, center, marker="x", color="red", markersize=10, markeredgewidth=2)
    _build_legend(ax, present_types)
    max_extent_m = _max_distance_from_ego_m(elements, pose) if pose is not None else None
    extent_str = f", max_ext={max_extent_m:.2f} m" if max_extent_m is not None else ""
    ax.set_title(f"{sample_id}  ({len(elements)} el{extent_str})", fontsize=9)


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


def _render_global(ax, elements: list[MapElement]) -> None:
    """Render a multi-sample UTM scatter — no BEV underlay, all geometries in raw UTM xy."""
    present_types: set[ElementType] = set()
    for el in elements:
        _draw_element_on_axes(ax, el, in_pixels=False, style="-")
        present_types.add(el.element_type)
    ax.set_aspect("equal")
    ax.set_xlabel("UTM x (m)")
    ax.set_ylabel("UTM y (m)")
    ax.grid(True, alpha=0.3)
    _build_legend(ax, present_types)
    ax.set_title(f"global UTM view — {len(elements)} elements")


def _load_dataset_index(pipeline_cfg_path: Path):
    """Load the dataset declared in pipeline.yaml and return a key → sample lookup.

    Returns ``None`` when the dataset can't be constructed (e.g. data root missing on this
    machine) so the caller can fall back to ``--no-bev`` rendering. The full ``key → index``
    map is built up-front; cost is one dict comprehension over the dataset's pose list.
    """
    from data.datasets.base import dataset_from_config

    try:
        cfg = load_config(pipeline_cfg_path)
        dataset = dataset_from_config(cfg["dataset"])
    except Exception as e:
        log.warning("could not load dataset from %s: %s — falling back to no-BEV mode", pipeline_cfg_path, e)
        return None

    poses = getattr(dataset, "_poses", None)
    if poses is None:
        log.warning("dataset has no ``_poses`` index — falling back to no-BEV mode")
        return None
    key_to_index: dict[str, int] = {pose.key: i for i, pose in enumerate(poses)}

    def lookup(sample_id: str):
        idx = key_to_index.get(sample_id)
        if idx is None:
            return None
        return dataset[idx]

    return lookup


def _pick_sample_ids(grouped: dict[str, list[MapElement]], requested: str | None, grid: int) -> list[str]:
    """Decide which sample ids to render based on CLI flags."""
    if requested is not None:
        if requested not in grouped:
            raise SystemExit(
                f"sample id {requested!r} not found in queue.jsonl. "
                f"Available (first 10): {list(grouped)[:10]}"
            )
        return [requested]
    candidates = [s for s in grouped if s]  # drop the "" bucket
    if grid > 1:
        return candidates[:grid]
    return candidates[:1]


def _figsize_for(n: int) -> tuple[float, float]:
    cols = math.ceil(math.sqrt(n))
    rows = math.ceil(n / cols)
    return (5.0 * cols, 5.0 * rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path, help="Inference output directory (contains review/queue.jsonl)")
    parser.add_argument("--sample-id", default=None, help="Render this exact sample id (overrides --grid)")
    parser.add_argument("--grid", type=int, default=1, help="Render this many samples in a grid (default: 1)")
    parser.add_argument("--no-bev", action="store_true", help="Skip the dataset; render UTM xy only (single global plot)")
    parser.add_argument("--pipeline-config", type=Path, default=Path("configs/pipeline.yaml"))
    parser.add_argument("--out", type=Path, default=None, help="Save the figure to this path instead of showing it")
    args = parser.parse_args()

    setup_logging()

    queue_path = args.run_dir / "review" / "queue.jsonl"
    if not queue_path.exists():
        raise SystemExit(f"no queue.jsonl at {queue_path} — did inference produce review elements?")

    queued = list(ReviewQueue(queue_path))
    log.info("loaded %d elements from %s", len(queued), queue_path)

    if args.no_bev:
        fig, ax = plt.subplots(figsize=(10, 10))
        _render_global(ax, queued)
    else:
        grouped = _group_by_sample(queued)
        sample_ids = _pick_sample_ids(grouped, args.sample_id, args.grid)
        lookup = _load_dataset_index(args.pipeline_config)
        if lookup is None:
            log.warning("dataset unavailable — falling back to --no-bev")
            fig, ax = plt.subplots(figsize=(10, 10))
            _render_global(ax, queued)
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
                _render_sample(ax, sample_id, grouped[sample_id], bev_image=bev, pose=pose)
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
