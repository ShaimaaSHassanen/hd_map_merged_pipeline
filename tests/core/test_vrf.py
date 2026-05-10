"""Direct unit tests for ``core.vrf`` — VRF / UTM / BEV-pixel transforms.

The VRF transform is a pure 2D rotate-translate; tests pin the round-trip, the
identity-at-origin case, the rotation direction, and the input-shape validation. The
``utm_to_bev_pixel`` / ``bev_pixel_to_utm`` helpers wrap the UTM ↔ VRF ↔ pixel chain
into single calls; their tests pin both the round-trip and that they produce identical
results to the inlined chain they replace (so the head's GT-rasterization path and the
aggregator's pixel-extraction path can't diverge silently).
"""
from __future__ import annotations

import numpy as np
import pytest

from core.vrf import bev_pixel_to_utm, utm_to_bev_pixel, utm_to_vrf, vrf_to_utm


def test_round_trip_preserves_points():
    """``vrf_to_utm(utm_to_vrf(x))`` recovers the original UTM points."""
    pts = np.array([[100.0, 200.0, 1.0], [105.0, 198.0, 0.5]], dtype=np.float64)
    vrf = utm_to_vrf(pts, pose_x=100.0, pose_y=200.0, yaw_deg=37.0)
    utm = vrf_to_utm(vrf, pose_x=100.0, pose_y=200.0, yaw_deg=37.0)
    assert np.allclose(pts, utm, atol=1e-9)


def test_identity_at_zero_pose_zero_yaw():
    """At ``pose=(0, 0)`` + ``yaw=0`` UTM coordinates pass through unchanged."""
    pts = np.array([[1.0, 2.0, 3.0], [-4.0, 5.0, 6.0]], dtype=np.float64)
    vrf = utm_to_vrf(pts, 0.0, 0.0, 0.0)
    assert np.allclose(vrf, pts, atol=1e-12)


def test_yaw_90_rotates_east_to_negative_y():
    """Pose facing north (``yaw=90``): a UTM point one meter east lands on VRF ``(0, -1, 0)``.

    +x in VRF is the vehicle heading; +y is to the vehicle's left. With ``yaw=90`` the
    vehicle faces UTM north, so UTM east is on the vehicle's right (negative y in VRF).
    """
    pts = np.array([[1.0, 0.0, 0.0]], dtype=np.float64)
    vrf = utm_to_vrf(pts, pose_x=0.0, pose_y=0.0, yaw_deg=90.0)
    assert np.allclose(vrf[0], np.array([0.0, -1.0, 0.0]), atol=1e-9)


def test_wrong_shape_raises():
    """Both transforms validate ``(N, 3)`` input shape."""
    bad = np.zeros((3,))
    with pytest.raises(ValueError, match=r"\(N, 3\)"):
        utm_to_vrf(bad, 0.0, 0.0, 0.0)
    with pytest.raises(ValueError, match=r"\(N, 3\)"):
        vrf_to_utm(np.zeros((4, 2)), 0.0, 0.0, 0.0)


def test_bev_pixel_round_trip_recovers_utm_xy():
    """``bev_pixel_to_utm(utm_to_bev_pixel(x))`` recovers UTM xy (z drops to 0 — BEV is 2.5D)."""
    from _fixtures import pose

    p = pose(x_utm=564000.0, y_utm=5934000.0, yaw_deg=37.0)
    utm_in = np.array([
        [564005.0, 5934003.0, 0.0],
        [563995.0, 5934010.0, 0.0],
    ], dtype=np.float64)
    pixels = utm_to_bev_pixel(utm_in, p)
    utm_out = bev_pixel_to_utm(pixels, p)
    assert np.allclose(utm_in[:, :2], utm_out[:, :2], atol=1e-6)
    assert np.allclose(utm_out[:, 2], 0.0)


def test_utm_to_bev_pixel_matches_inlined_chain():
    """The helper must produce the same pixel coords as the inlined ``utm_to_vrf`` →
    ``vrf_to_pixel`` chain it replaces. Drift between the two would silently mis-align
    the head's GT raster vs the aggregator's pixel extraction.
    """
    from _fixtures import pose
    from loaders.bev_image import vrf_to_pixel

    p = pose(x_utm=564000.0, y_utm=5934000.0, yaw_deg=22.5)
    utm = np.array([[564010.0, 5934005.0, 1.0], [563990.0, 5933995.0, 0.0]], dtype=np.float64)

    helper_px = utm_to_bev_pixel(utm, p)
    inlined_vrf = utm_to_vrf(utm, p.x_utm, p.y_utm, p.yaw_deg)
    inlined_px = vrf_to_pixel(inlined_vrf[:, :2])
    assert np.allclose(helper_px, inlined_px, atol=1e-9)


def test_bev_pixel_to_utm_matches_inlined_chain():
    """Mirror of the previous test for the inverse direction."""
    from _fixtures import pose
    from heads._seg_postprocess import pixel_polyline_to_vrf

    p = pose(x_utm=564000.0, y_utm=5934000.0, yaw_deg=-13.0)
    pixels = np.array([[400.0, 600.0], [500.0, 512.0]], dtype=np.float64)

    helper_utm = bev_pixel_to_utm(pixels, p)
    inlined_vrf = pixel_polyline_to_vrf(pixels)
    inlined_utm = vrf_to_utm(inlined_vrf, p.x_utm, p.y_utm, p.yaw_deg)
    assert np.allclose(helper_utm, inlined_utm, atol=1e-9)


def test_utm_to_bev_pixel_centre_pixel_at_pose_origin():
    """A UTM point at the pose origin lands at the BEV centre pixel (regardless of yaw)."""
    from _fixtures import pose
    from loaders.bev_image import BEV_SIZE_PX

    p = pose(x_utm=100.0, y_utm=200.0, yaw_deg=45.0)
    pixels = utm_to_bev_pixel(np.array([[100.0, 200.0, 0.0]]), p)
    centre = BEV_SIZE_PX / 2.0
    assert np.allclose(pixels[0], [centre, centre], atol=1e-9)
