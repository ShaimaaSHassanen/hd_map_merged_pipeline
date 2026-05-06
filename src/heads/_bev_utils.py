"""Shared BEV-modality utilities for ground-attending heads.

These helpers are modality-specific (assume the BEV pixel coordinate convention from
``loaders/bev_image.py``) but head-agnostic — every ground-attending head needs to back-project
from BEV pixel space to UTM, and the MVP heads share an identical mask → polyline decoder.
Living under ``src/heads/_*`` rather than ``src/branches/ground/heads/*`` keeps heads from
importing across the modality boundary into ``branches/`` per the convention in
[CLAUDE.md](../../.claude/CLAUDE.md) (rule 5).

PR-3a (this commit) extracts the helpers from ``branches/ground/heads/base.py``. PR-3b builds
the new top-level ``QueryHead`` subclasses on top of these. PR-3c deletes the legacy file.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polyline3D
from core.mask_utils import connected_components as _connected_components
from data.sample import Sample
from loaders.bev_image import BEV_RESOLUTION_M, BEV_SIZE_PX


def bev_pixel_to_utm(
    pixel: tuple[int, int],
    pose,
    image_size: int = BEV_SIZE_PX,
) -> tuple[float, float]:
    """Inverse of ``branches.ground.targets.utm_to_bev_pixels`` for a single ``(row, col)``.

    ``image_size`` lets back-projection follow a cropped BEV: the half-extent the head's
    feature map covers is derived from ``image_size * BEV_RESOLUTION_M / 2`` (e.g. 12.8 m
    when ``image_size=512``). Resolution stays at 0.05 m/px regardless.
    """
    half_extent_m = image_size * BEV_RESOLUTION_M / 2.0
    row, col = pixel
    x_vrf = half_extent_m - row * BEV_RESOLUTION_M
    y_vrf = half_extent_m - col * BEV_RESOLUTION_M
    yaw_rad = np.deg2rad(pose.yaw_deg)
    cos_y, sin_y = np.cos(yaw_rad), np.sin(yaw_rad)
    dx = cos_y * x_vrf - sin_y * y_vrf
    dy = sin_y * x_vrf + cos_y * y_vrf
    return float(pose.x_utm + dx), float(pose.y_utm + dy)


def elements_from_mask(
    prob_mask: np.ndarray,
    sample: Sample,
    element_type: ElementType,
    source: SourceInfo,
    extra_attributes: dict[str, Any] | None = None,
    threshold: float = 0.5,
    min_pixels: int = 40,
) -> list[MapElement]:
    """Convert a per-pixel probability mask to ``MapElement`` polylines (MVP).

    Connected-component decomposition. For each component above ``min_pixels``:
    - Compute the bounding box's longest dimension and use it as the line direction.
    - Emit a 2-vertex polyline at the component centroid extending along that direction,
      back-projected to UTM via ``sample.sample_pose``.

    This is a coarse MVP — just enough to round-trip output through fusion / export. A real
    implementation would do skeletonization → polyline tracing for fidelity.
    """
    out: list[MapElement] = []
    binary = prob_mask >= threshold
    if not binary.any():
        return out

    components = _connected_components(binary)
    pose = sample.sample_pose
    image_size = int(prob_mask.shape[0])
    for comp_pixels, comp_score in components:
        if len(comp_pixels) < min_pixels:
            continue
        rows = comp_pixels[:, 0]
        cols = comp_pixels[:, 1]
        r_min, r_max = int(rows.min()), int(rows.max())
        c_min, c_max = int(cols.min()), int(cols.max())
        if (r_max - r_min) >= (c_max - c_min):
            p_a = (r_min, (c_min + c_max) // 2)
            p_b = (r_max, (c_min + c_max) // 2)
        else:
            p_a = ((r_min + r_max) // 2, c_min)
            p_b = ((r_min + r_max) // 2, c_max)

        utm_a = bev_pixel_to_utm(p_a, pose, image_size=image_size)
        utm_b = bev_pixel_to_utm(p_b, pose, image_size=image_size)
        polyline = Polyline3D(
            points=np.array([[utm_a[0], utm_a[1], 0.0], [utm_b[0], utm_b[1], 0.0]], dtype=np.float64),
            frame="utm",
        )
        attrs: dict[str, Any] = dict(extra_attributes or {})
        el = MapElement(
            element_type=element_type,
            geometry=polyline,
            attributes=attrs,
            confidence=float(comp_score),
            source=source,
        )
        out.append(el)
    return out


__all__ = ["bev_pixel_to_utm", "elements_from_mask"]
