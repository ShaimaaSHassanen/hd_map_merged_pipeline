"""``BEVRandomFlip`` — GT-aware horizontal/vertical flip.

The augmenter mirrors the BEV image AND the GT polylines through the same VRF axis at the
sample pose. Tests pin:

- ``p=1`` always fires; ``p=0`` is identity.
- A double-flip round-trips both pixels and polyline endpoints back to the original
  (within float tolerance).
- The flip axis is pose-aware: a horizontal flip at yaw=0 mirrors UTM y; at yaw=90° it
  mirrors UTM x (because the VRF y-axis is along UTM −x at that heading).
- Polygon geometries flip the same way as polylines.
- Constructor rejects bad axis / p out-of-range.
"""
from __future__ import annotations

import numpy as np
import pytest

from _fixtures import empty_pc, pose
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from data.augmentations.random_flip import BEVRandomFlip
from data.sample import Sample


def _bev() -> np.ndarray:
    return np.tile(np.arange(8, dtype=np.uint8)[None, :, None], (8, 1, 3))


def _polyline_sample(*, yaw_deg: float = 0.0) -> Sample:
    pts = np.array([[1.0, 2.0, 0.0], [4.0, 6.0, 0.0]], dtype=np.float64)
    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=pts),
    )
    return Sample(
        sample_pose=pose(yaw_deg=yaw_deg),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=_bev(),
        gt_elements=[el],
    )


def test_p_zero_is_identity():
    """``p=0`` never fires — BEV and polyline are untouched."""
    sample = _polyline_sample()
    original_bev = sample.bev_image.copy()
    original_pts = sample.gt_elements[0].geometry.points.copy()

    aug = BEVRandomFlip(axis="horizontal", p=0.0)
    out = aug(sample, np.random.default_rng(0))
    np.testing.assert_array_equal(out.bev_image, original_bev)
    np.testing.assert_array_equal(out.gt_elements[0].geometry.points, original_pts)


def test_p_one_always_fires_horizontal():
    """``p=1`` always fires — BEV columns reversed, polyline y mirrored at yaw=0."""
    sample = _polyline_sample()
    original_bev = sample.bev_image.copy()

    aug = BEVRandomFlip(axis="horizontal", p=1.0)
    out = aug(sample, np.random.default_rng(0))
    np.testing.assert_array_equal(out.bev_image, np.flip(original_bev, axis=1))
    # Yaw=0 → VRF horizontal axis aligns with UTM y; flipping mirrors y around pose.y_utm=0.
    pts = out.gt_elements[0].geometry.points
    assert pts[0, 0] == pytest.approx(1.0)
    assert pts[0, 1] == pytest.approx(-2.0)
    assert pts[1, 0] == pytest.approx(4.0)
    assert pts[1, 1] == pytest.approx(-6.0)


def test_double_flip_round_trips_to_identity():
    """Flipping twice with the same augmenter restores the original state.

    Catches any sign / axis bug in ``_flip_points_about_pose`` — a self-inverse op must
    compose to identity.
    """
    sample = _polyline_sample(yaw_deg=37.5)
    original_bev = sample.bev_image.copy()
    original_pts = sample.gt_elements[0].geometry.points.copy()

    aug = BEVRandomFlip(axis="horizontal", p=1.0)
    rng = np.random.default_rng(0)
    once = aug(sample, rng)
    twice = aug(once, rng)
    np.testing.assert_array_equal(twice.bev_image, original_bev)
    np.testing.assert_allclose(twice.gt_elements[0].geometry.points, original_pts, atol=1e-12)


def test_horizontal_flip_at_yaw_90_mirrors_utm_x():
    """At yaw=90° the VRF horizontal axis points along UTM −x; flip mirrors UTM x."""
    sample = _polyline_sample(yaw_deg=90.0)
    aug = BEVRandomFlip(axis="horizontal", p=1.0)
    out = aug(sample, np.random.default_rng(0))
    pts = out.gt_elements[0].geometry.points
    # x=1 → x=-1, x=4 → x=-4; y untouched (well, transformed but consistent).
    assert pts[0, 0] == pytest.approx(-1.0, abs=1e-9)
    assert pts[1, 0] == pytest.approx(-4.0, abs=1e-9)
    assert pts[0, 1] == pytest.approx(2.0, abs=1e-9)
    assert pts[1, 1] == pytest.approx(6.0, abs=1e-9)


def test_vertical_axis_flips_bev_rows():
    """``axis='vertical'`` flips the BEV along axis 0 (rows / fore-aft)."""
    sample = _polyline_sample()
    original_bev = sample.bev_image.copy()
    aug = BEVRandomFlip(axis="vertical", p=1.0)
    out = aug(sample, np.random.default_rng(0))
    np.testing.assert_array_equal(out.bev_image, np.flip(original_bev, axis=0))


def test_polygon_geometry_flips_like_polyline():
    """``Polygon3D`` GT must flip vertex-wise, mirroring the polyline contract."""
    poly_pts = np.array(
        [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 2.0, 0.0], [0.0, 2.0, 0.0]],
        dtype=np.float64,
    )
    el = MapElement(
        element_type=ElementType.MARKING_POLYGON,
        geometry=Polygon3D(points=poly_pts),
    )
    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=_bev(),
        gt_elements=[el],
    )
    aug = BEVRandomFlip(axis="horizontal", p=1.0)
    out = aug(sample, np.random.default_rng(0))
    flipped = out.gt_elements[0].geometry.points
    # y mirrored about pose.y_utm=0 at yaw=0.
    np.testing.assert_allclose(flipped[:, 0], poly_pts[:, 0])
    np.testing.assert_allclose(flipped[:, 1], -poly_pts[:, 1])


def test_invalid_axis_raises():
    with pytest.raises(ValueError, match="axis"):
        BEVRandomFlip(axis="diagonal", p=0.5)


def test_invalid_p_raises():
    with pytest.raises(ValueError, match="p must be"):
        BEVRandomFlip(axis="horizontal", p=1.5)
