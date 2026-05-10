"""TensorBoard image rendering for validation samples.

Produces per-sample BEV-underlay images with predicted ``MapElement`` overlays + thin
GT outlines for comparison, suitable for ``SummaryWriter.add_image``.

The renderer consumes ``MapElement`` objects (not raw model logits) so it works for any
:class:`branches.base.QueryHead` regardless of whether it's a DETR-style query head or a
self-contained segmentation head — same downstream contract everywhere.
"""
from __future__ import annotations

from typing import Iterable

import cv2
import numpy as np

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from core.vrf import utm_to_vrf
from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX, vrf_to_pixel


# RGB colours per element type (mirrors `scripts/visualize_inference.py::_TYPE_COLORS` so
# both renderers paint the same kind in the same colour). Values picked to be readable on
# a dark BEV underlay.
_TYPE_RGB: dict[ElementType, tuple[int, int, int]] = {
    ElementType.MARKING_LINE: (255, 213, 79),       # amber
    ElementType.MARKING_POLYGON: (79, 195, 247),    # cyan
    ElementType.CURB: (174, 213, 129),              # lime
    ElementType.LANE: (186, 104, 200),              # purple
    ElementType.RELATION: (239, 83, 80),            # red
    ElementType.TRAFFIC_SIGN: (255, 138, 101),
    ElementType.TRAFFIC_LIGHT: (255, 241, 118),
    ElementType.POLE: (144, 164, 174),
    ElementType.CONSTRUCTION_OBSTACLE: (161, 136, 127),
    ElementType.CONSTRUCTION_SITE: (161, 136, 127),
}
_DEFAULT_RGB: tuple[int, int, int] = (255, 255, 255)
_GT_OUTLINE_RGB: tuple[int, int, int] = (255, 255, 255)


def render_sample_predictions(
    sample: Sample,
    predictions: Iterable[MapElement],
    *,
    gt_elements: Iterable[MapElement] | None = None,
) -> np.ndarray:
    """Render a ``(3, H, W)`` uint8 BEV image with prediction + GT overlays.

    Returns the channel-first layout TensorBoard expects from ``add_image``. Predictions
    are drawn in their per-element-type colour at thickness 2; GT elements are drawn as
    a thin white outline at thickness 1 so the comparison reads as "did my colourful
    predictions land on top of the white GT?".

    Elements with empty geometry, non-(polyline/polygon) geometry, or all vertices outside
    the BEV crop are silently dropped — the renderer assumes the caller is showing what
    the model actually emitted, not what it intended to emit.
    """
    bev = sample.bev_image
    if bev is None:
        # Caller asked for a render but the sample has no BEV — return a blank canvas
        # rather than raising, so val pipelines stay robust to missing modalities.
        canvas = np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    else:
        intensity = bev[..., 0] if bev.ndim == 3 else bev
        canvas = np.stack([intensity, intensity, intensity], axis=-1)
        if canvas.dtype != np.uint8:
            canvas = canvas.astype(np.uint8)

    pose = sample.sample_pose
    # GT first so predictions paint on top of it (the predictions are what we're
    # *evaluating*; a misaligned prediction reading "I covered the GT" is more useful
    # than the inverse).
    for el in gt_elements or []:
        _draw_one(canvas, el, pose=pose, color=_GT_OUTLINE_RGB, thickness=1, fill=False)
    for el in predictions:
        color = _TYPE_RGB.get(el.element_type, _DEFAULT_RGB)
        _draw_one(canvas, el, pose=pose, color=color, thickness=2, fill=True)

    # Channel-first conversion for TB's add_image.
    return np.transpose(canvas, (2, 0, 1))


def _draw_one(
    canvas: np.ndarray,
    el: MapElement,
    *,
    pose,
    color: tuple[int, int, int],
    thickness: int,
    fill: bool,
) -> None:
    """Project ``el``'s geometry to BEV pixels and draw it onto ``canvas`` in-place.

    Polylines are drawn with ``cv2.polylines``; polygons with a translucent
    ``cv2.fillPoly`` (alpha 0.35) plus an outline so individual instances stay readable
    even when they overlap. ``fill=False`` skips the polygon fill (used for GT outlines).
    """
    geom = el.geometry
    if not isinstance(geom, (Polyline3D, Polygon3D)):
        return
    pts_utm = geom.points
    if pts_utm.shape[0] == 0:
        return
    pts_vrf = utm_to_vrf(pts_utm, pose.x_utm, pose.y_utm, pose.yaw_deg)
    pts_px = vrf_to_pixel(pts_vrf[:, :2]).astype(np.int32)
    pts_cv = pts_px.reshape(-1, 1, 2)
    if isinstance(geom, Polygon3D):
        if fill:
            overlay = canvas.copy()
            cv2.fillPoly(overlay, [pts_cv], color)
            cv2.addWeighted(overlay, 0.35, canvas, 0.65, 0.0, dst=canvas)
        cv2.polylines(canvas, [pts_cv], isClosed=True, color=color, thickness=thickness)
    else:
        cv2.polylines(canvas, [pts_cv], isClosed=False, color=color, thickness=thickness)


__all__ = ["render_sample_predictions"]
