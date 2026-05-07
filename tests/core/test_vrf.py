"""Direct unit tests for ``core.vrf.utm_to_vrf`` / ``vrf_to_utm``.

The VRF transform is a pure 2D rotate-translate; tests pin the round-trip, the
identity-at-origin case, the rotation direction, and the input-shape validation.
"""
from __future__ import annotations

import numpy as np
import pytest

from core.vrf import utm_to_vrf, vrf_to_utm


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
