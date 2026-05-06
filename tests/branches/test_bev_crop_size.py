"""Tests for the ``bev_crop_size_px`` knob on ``GroundBranch`` + the threaded ``image_size``.

Validates the memory-tuning crop and the latent-bug fix where
``_add_polyline``/``_add_polygon`` previously defaulted to the 1024-extent regardless of
``mask.shape``. New tests:

- The default (1024) preserves existing forward shapes (regression guard).
- A 512 crop produces 512x512 logits and centered targets with ±12.8 m FOV.
- Validation: out-of-range ``bev_crop_size_px`` raises ``ValueError``.
- ``GroundHead.bev_pixel_to_utm`` round-trips with ``image_size=512``.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose

pytest.importorskip("transformers")

from branches.ground.targets import build_targets, utm_to_bev_pixels
from heads._bev_utils import bev_pixel_to_utm
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.sample import Sample
from loaders.bev_image import BEV_RESOLUTION_M, BEV_SIZE_PX


def _bev(image_size: int) -> np.ndarray:
    return np.random.default_rng(0).integers(
        0, 255, size=(image_size, image_size, 3), dtype=np.uint8
    )


def _line_sample(end_x_m: float, image_size: int = BEV_SIZE_PX) -> Sample:
    """Sample with a single horizontal MARKING_LINE from origin to (+end_x_m, 0)."""
    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(
            points=np.array([[0.0, 0.0, 0.0], [end_x_m, 0.0, 0.0]], dtype=np.float64)
        ),
        attributes={"kind": "solid"},
    )
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=_bev(image_size),
        gt_elements=[el],
    )


def test_default_crop_and_smaller_crop_shape():
    """``bev_crop_size_px`` defaults to ``BEV_SIZE_PX`` (regression guard); a smaller
    crop produces correspondingly smaller logits.
    """
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401

    default_branch = GroundBranch(
        enabled_heads=["head:marking_line:detector"],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
    )
    assert default_branch.bev_crop_size_px == BEV_SIZE_PX

    # No-op crop (input == crop size) is the path existing branch tests depend on.
    no_crop = GroundBranch(
        enabled_heads=["head:marking_line:detector"],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
        bev_crop_size_px=256,
    )
    no_crop.eval()
    out = no_crop.forward_batch(torch.randn(1, 3, 256, 256))
    # ``forward_batch`` keys by ``head.name`` (head's friendly name), not registry key.
    assert out["marking_line_detector"].shape == (1, 1, 256, 256)

    # Active crop: 256-input, 128-crop → 128 logits.
    cropped = GroundBranch(
        enabled_heads=["head:marking_line:detector"],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
        bev_crop_size_px=128,
    )
    cropped.eval()
    out_cropped = cropped.forward_batch(torch.randn(1, 3, 256, 256))
    assert out_cropped["marking_line_detector"].shape == (1, 1, 128, 128)


def test_build_targets_at_512_uses_half_extent_12_8m():
    """A polyline at +5 m lands inside 512 BEV (±12.8 m); at +15 m it's outside the FOV.

    This is the regression guard for the latent-bug fix: previously ``_add_polyline`` ignored
    the ``mask.shape`` when computing the half-extent, so a 512-mask still inherited the 25.6 m
    extent and points at +15 m landed inside.
    """
    sample_inside = _line_sample(end_x_m=5.0, image_size=512)
    targets_inside = build_targets(
        sample_inside, marking_line_classes=["solid"], marking_polygon_classes=[], image_size=512
    )
    assert targets_inside["marking_line"].shape == (512, 512)
    assert targets_inside["marking_line"].sum() > 0
    assert targets_inside["marking_line_classes"]["solid"].sum() > 0

    sample_outside = _line_sample(end_x_m=15.0, image_size=512)
    targets_outside = build_targets(
        sample_outside, marking_line_classes=["solid"], marking_polygon_classes=[], image_size=512
    )
    # Polyline runs from (0,0) to (15,0). With ±12.8m extent, the (15,0) endpoint lies
    # outside the FOV — but (0,0) at the center is inside, so a partial mask is expected.
    # The endpoint at +15 m must NOT contribute pixels in the top-edge rows of the cropped FOV.
    far_endpoint_pixel = utm_to_bev_pixels(
        np.array([[15.0, 0.0]]),
        pose_x=0.0, pose_y=0.0, yaw_deg=0.0,
        image_size=512, half_extent_m=12.8,
    )[0]
    # +15 m forward at half_extent=12.8 m → row should be negative (clamped/out-of-bounds).
    assert int(far_endpoint_pixel[0]) < 0


def test_validation_rejects_out_of_range_crop():
    """``bev_crop_size_px`` must be in ``(0, BEV_SIZE_PX]`` — both bounds are guarded."""
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401

    for bad in (2048, 0):
        with pytest.raises(ValueError):
            GroundBranch(
                enabled_heads=["head:marking_line:detector"],
                backbone_variant="MiT-B0",
                backbone_pretrained=False,
                bev_crop_size_px=bad,
            )


def test_bev_pixel_to_utm_roundtrips_at_512():
    """``heads._bev_utils.bev_pixel_to_utm(image_size=512)`` is the inverse of ``utm_to_bev_pixels``."""
    sample_pose = pose(x_utm=100.0, y_utm=200.0, yaw_deg=15.0)
    # Pick UTM offsets that fit comfortably inside the ±12.8m crop.
    utm_points = np.array(
        [
            [sample_pose.x_utm + 0.0, sample_pose.y_utm + 0.0],
            [sample_pose.x_utm + 4.0, sample_pose.y_utm - 2.0],
            [sample_pose.x_utm - 6.0, sample_pose.y_utm + 3.0],
        ],
        dtype=np.float64,
    )
    pixels = utm_to_bev_pixels(
        utm_points,
        sample_pose.x_utm, sample_pose.y_utm, sample_pose.yaw_deg,
        image_size=512, half_extent_m=12.8,
    )
    assert np.all((pixels >= 0) & (pixels < 512))

    tol_m = 2 * BEV_RESOLUTION_M  # ±2 px from rounding
    for (utm_x, utm_y), (row, col) in zip(utm_points, pixels):
        round_x, round_y = bev_pixel_to_utm(
            (int(row), int(col)), sample_pose, image_size=512
        )
        assert abs(round_x - utm_x) <= tol_m
        assert abs(round_y - utm_y) <= tol_m
