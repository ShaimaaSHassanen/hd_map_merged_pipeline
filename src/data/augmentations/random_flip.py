"""GT-aware horizontal / vertical flip of the BEV image.

Flipping the BEV pixels alone would silently misalign the GT polylines / polygons against
the targets. This augmenter rebuilds ``gt_elements`` so every geometry is flipped through
the *same* sample-pose-centric axis the BEV was flipped through.

Geometry is in UTM. The flip axis is the corresponding VRF axis at the sample pose:

- ``horizontal`` (most common) — flips left/right relative to vehicle heading. In VRF that's
  the y-axis. Mirror each point about the line ``y_vrf = 0`` (which in UTM passes through
  ``sample.sample_pose.(x_utm, y_utm)`` along the heading direction).
- ``vertical`` — flips fore/aft. Mirrors about the VRF x-axis. Rarely useful in driving
  scenes (cars don't drive backwards) — included for symmetry and unit-test coverage.

Stop lines / chevrons / arrows have an explicit orientation; flipping them changes the
class semantically (a left-turn arrow becomes a right-turn arrow). Phase 1's classifier
heads predict by visual feature alone, so the flipped arrow is mislabeled. **`horizontal`
must be off by default for arrow-classifier training** — the trainer config keeps ``p`` low
or the user disables it. Future per-class flip rules (a swap-table that turns
``arrow_left`` → ``arrow_right`` on flip) live in this module's TODOs.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace as _replace

import numpy as np

from core.element import MapElement
from core.geometry import Polygon3D, Polyline3D
from data.augmentations.base import Augmenter
from data.sample import Sample


class BEVRandomFlip(Augmenter):
    """Flip the BEV (and aligned GT geometry) along the VRF horizontal or vertical axis.

    Args:
        axis: ``"horizontal"`` (left/right relative to vehicle heading) or ``"vertical"``
            (fore/aft). Horizontal is the typical training augmenter for ground markings.
        p: Probability of firing on any given call. ``p=1.0`` always fires.
    """

    name = "random_flip"

    def __init__(self, axis: str = "horizontal", p: float = 0.5) -> None:
        if axis not in ("horizontal", "vertical"):
            raise ValueError(f"axis must be 'horizontal' or 'vertical'; got {axis!r}")
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"p must be in [0, 1]; got {p}")
        self.axis = axis
        self.p = float(p)

    def __call__(self, sample: Sample, rng: np.random.Generator) -> Sample:
        if rng.random() >= self.p:
            return sample

        # 1. Flip the BEV image. ``axis="horizontal"`` mirrors columns (left↔right), which
        #    in image-axis terms means flipping along axis=1.
        bev = sample.bev_image
        if self.axis == "horizontal":
            sample.bev_image = np.ascontiguousarray(np.flip(bev, axis=1))
        else:
            sample.bev_image = np.ascontiguousarray(np.flip(bev, axis=0))

        # 2. Mirror GT geometry through the corresponding VRF axis at the sample pose.
        if sample.gt_elements:
            sample.gt_elements = [
                _flipped_element(el, sample.sample_pose, self.axis)
                for el in sample.gt_elements
            ]
        return sample


def _flipped_element(el: MapElement, pose, axis: str) -> MapElement:
    """Return a copy of ``el`` whose UTM geometry is mirrored across the pose-centric VRF axis.

    For polylines / polygons, mirrors each vertex. Other geometries pass through unchanged
    today (extend here when point-with-attributes / box geometries land — Phase 3).
    """
    geom = el.geometry
    if isinstance(geom, Polyline3D):
        new_points = _flip_points_about_pose(geom.points, pose, axis)
        return _replace(el, geometry=_replace(geom, points=new_points))
    if isinstance(geom, Polygon3D):
        new_points = _flip_points_about_pose(geom.points, pose, axis)
        return _replace(el, geometry=_replace(geom, points=new_points))
    # Unknown geometry kind — return unchanged. (Augmenters that need to support new
    # geometry types should be extended here, not silently mis-augmented.)
    return deepcopy(el)


def _flip_points_about_pose(
    points_utm: np.ndarray, pose, axis: str
) -> np.ndarray:
    """Mirror ``points_utm`` ``(N, 3)`` about the VRF ``axis`` line through the pose.

    Algorithm: rotate UTM into VRF (sample-pose-centered, heading-aligned) → flip the
    chosen VRF coord → rotate back to UTM. The z coordinate is untouched.
    """
    if points_utm.size == 0:
        return points_utm.copy()

    yaw_rad = np.deg2rad(pose.yaw_deg)
    cos_y, sin_y = np.cos(yaw_rad), np.sin(yaw_rad)
    # UTM → VRF rotation (transpose of yaw rotation)
    dx_utm = points_utm[:, 0] - pose.x_utm
    dy_utm = points_utm[:, 1] - pose.y_utm
    x_vrf = cos_y * dx_utm + sin_y * dy_utm
    y_vrf = -sin_y * dx_utm + cos_y * dy_utm

    if axis == "horizontal":
        y_vrf = -y_vrf
    else:
        x_vrf = -x_vrf

    # VRF → UTM (forward yaw rotation)
    new_dx = cos_y * x_vrf - sin_y * y_vrf
    new_dy = sin_y * x_vrf + cos_y * y_vrf
    out = points_utm.copy()
    out[:, 0] = pose.x_utm + new_dx
    out[:, 1] = pose.y_utm + new_dy
    return out


__all__ = ["BEVRandomFlip"]
