"""Per-element ground-truth extraction for query-based ground heads.

Query-based heads supervise via Hungarian matching between predicted query slots and a
variable-length list of GT elements. The supervision target is therefore a list of
per-element tuples — control-point geometry in the sample's vehicle reference frame plus
optional per-class binary labels — not a dense pixel-mask.

For each sample, this module produces:

- ``geometry``: ``Tensor (num_elements, num_points, 3)`` — control points in vehicle
  frame meters (origin at vehicle pose, +x forward, +y left, z passed through). Polylines
  use arc-length resampling; polygons use perimeter resampling. Both produce ``num_points``
  evenly-spaced points so every prediction-target pair has matching shape.
- ``classes``: ``list[dict[str, float]]`` — one dict per element keyed by class name;
  values are 0.0 / 1.0 binary labels (a single GT element typically has exactly one class
  set to 1.0, the rest 0.0; the schema allows multi-label).

Coordinate path: GT geometry (UTM, from :class:`MapElement`) → vehicle reference frame
(translate by sample pose, rotate by ``-yaw``) → resample to ``num_points``.

Elements outside the BEV crop extent ``±half_extent_m`` are dropped (the encoder can't see
them, so supervising on them is noise). Used by every concrete query-based ground head's
``compute_loss``.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Type

import numpy as np
import torch

from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from core.vrf import utm_to_vrf
from data.sample import Sample
from loaders.bev_image import BEV_RESOLUTION_M, BEV_SIZE_PX


@dataclass
class ElementTargets:
    """Per-sample ground-truth bundle for one element type.

    ``geometry`` is ``(num_elements, num_points, 3)``. ``classes`` is a list of length
    ``num_elements``; entry ``i`` is a dict mapping each class name to 0.0 or 1.0 for
    element ``i``. Empty when the head doesn't classify.
    """

    geometry: torch.Tensor  # (M, K, 3) float32
    classes: list[dict[str, float]]

    def __len__(self) -> int:
        return int(self.geometry.shape[0])


def resample_polyline(points: np.ndarray, num_points: int) -> np.ndarray:
    """Resample an ``(N, 3)`` polyline to ``(num_points, 3)`` via arc-length parameterization.

    Endpoints are preserved; intermediate points are placed at uniform arc-length intervals.
    Degenerate inputs (N < 2 or zero total length) repeat the first point.
    """
    pts = np.asarray(points, dtype=np.float64)
    if pts.shape[0] < 2:
        return np.repeat(pts[:1] if len(pts) else np.zeros((1, 3)), num_points, axis=0)
    seg = np.diff(pts, axis=0)
    seg_len = np.sqrt((seg ** 2).sum(axis=1))
    cum = np.concatenate([[0.0], np.cumsum(seg_len)])
    total = cum[-1]
    if total < 1e-9:
        return np.repeat(pts[:1], num_points, axis=0)
    targets = np.linspace(0.0, total, num_points)
    out = np.empty((num_points, 3), dtype=np.float64)
    for d in range(3):
        out[:, d] = np.interp(targets, cum, pts[:, d])
    return out


def resample_polygon(points: np.ndarray, num_points: int) -> np.ndarray:
    """Resample polygon vertices to ``(num_points, 3)`` via uniform perimeter parameterization.

    Closes the loop implicitly (treats edge from last point back to first as part of the
    perimeter). Useful when GT polygons have variable vertex counts.
    """
    pts = np.asarray(points, dtype=np.float64)
    if pts.shape[0] < 3:
        return np.repeat(pts[:1] if len(pts) else np.zeros((1, 3)), num_points, axis=0)
    closed = np.vstack([pts, pts[:1]])
    seg = np.diff(closed, axis=0)
    seg_len = np.sqrt((seg ** 2).sum(axis=1))
    cum = np.concatenate([[0.0], np.cumsum(seg_len)])
    total = cum[-1]
    if total < 1e-9:
        return np.repeat(pts[:1], num_points, axis=0)
    targets = np.linspace(0.0, total, num_points, endpoint=False)
    out = np.empty((num_points, 3), dtype=np.float64)
    for d in range(3):
        out[:, d] = np.interp(targets, cum, closed[:, d])
    return out


def _is_inside_crop(geom_vrf: np.ndarray, half_extent_m: float) -> bool:
    """At least one control point falls inside the BEV crop extent."""
    if geom_vrf.shape[0] == 0:
        return False
    in_x = (geom_vrf[:, 0] > -half_extent_m) & (geom_vrf[:, 0] < half_extent_m)
    in_y = (geom_vrf[:, 1] > -half_extent_m) & (geom_vrf[:, 1] < half_extent_m)
    return bool((in_x & in_y).any())


def _extract_targets(
    sample: Sample,
    *,
    element_type: ElementType,
    geometry_cls: Type,
    resampler: Callable[[np.ndarray, int], np.ndarray],
    num_points: int,
    classes: list[str] | None = None,
    image_size: int = BEV_SIZE_PX,
) -> ElementTargets:
    """Per-sample target builder shared by polyline- and polygon-shaped elements.

    Filters ``sample.gt_elements`` to entries of ``element_type`` whose geometry is
    ``geometry_cls``, drops elements fully outside the BEV crop, projects to vehicle
    frame, and resamples via ``resampler`` to ``num_points``.
    """
    gt_elements = sample.require_gt(where=f"extract_targets({element_type.value})")
    pose = sample.sample_pose
    half_extent_m = image_size * BEV_RESOLUTION_M / 2.0
    classes = list(classes or [])

    geoms: list[np.ndarray] = []
    class_dicts: list[dict[str, float]] = []
    for el in gt_elements:
        if el.element_type is not element_type or not isinstance(el.geometry, geometry_cls):
            continue
        geom_vrf = utm_to_vrf(el.geometry.points, pose.x_utm, pose.y_utm, pose.yaw_deg)
        if not _is_inside_crop(geom_vrf, half_extent_m):
            continue
        geoms.append(resampler(geom_vrf, num_points))
        if classes:
            kind = el.kind
            class_dicts.append({c: 1.0 if c == kind else 0.0 for c in classes})
        else:
            class_dicts.append({})

    if not geoms:
        return ElementTargets(
            geometry=torch.zeros((0, num_points, 3), dtype=torch.float32),
            classes=[],
        )
    return ElementTargets(
        geometry=torch.from_numpy(np.stack(geoms, axis=0).astype(np.float32)),
        classes=class_dicts,
    )


def extract_polyline_targets(
    sample: Sample,
    *,
    element_type: ElementType,
    num_points: int,
    classes: list[str] | None = None,
    image_size: int = BEV_SIZE_PX,
) -> ElementTargets:
    """Build the per-sample polyline target bundle (curb / line / lane)."""
    return _extract_targets(
        sample,
        element_type=element_type,
        geometry_cls=Polyline3D,
        resampler=resample_polyline,
        num_points=num_points,
        classes=classes,
        image_size=image_size,
    )


def extract_polygon_targets(
    sample: Sample,
    *,
    num_points: int,
    classes: list[str] | None = None,
    image_size: int = BEV_SIZE_PX,
) -> ElementTargets:
    """Build the per-sample polygon target bundle (marking polygon)."""
    return _extract_targets(
        sample,
        element_type=ElementType.MARKING_POLYGON,
        geometry_cls=Polygon3D,
        resampler=resample_polygon,
        num_points=num_points,
        classes=classes,
        image_size=image_size,
    )


def extract_targets_batch(
    samples: Iterable[Sample],
    *,
    extractor: Callable[..., ElementTargets],
    **extractor_kwargs,
) -> list[ElementTargets]:
    """Apply a per-sample extractor across a batch.

    Returns a list of :class:`ElementTargets`, one per sample. Heads use this to feed
    Hungarian matching (which iterates per-sample anyway).
    """
    return [extractor(s, **extractor_kwargs) for s in samples]


__all__ = [
    "ElementTargets",
    "extract_polygon_targets",
    "extract_polyline_targets",
    "extract_targets_batch",
    "resample_polygon",
    "resample_polyline",
]
