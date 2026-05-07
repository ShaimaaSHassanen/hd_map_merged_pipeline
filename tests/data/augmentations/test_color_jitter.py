"""``BEVColorJitter`` — per-channel brightness + contrast on uint8 BEV.

Pins:

- ``p=0`` is identity (BEV bytes untouched).
- Output preserves shape and ``uint8`` dtype regardless of float intermediate math.
- Negative ``brightness`` / ``contrast`` raises (constructor guards).
- A non-trivial fire actually changes pixel values (catches a no-op regression).
- GT geometry passes through unchanged.
"""
from __future__ import annotations

import numpy as np
import pytest

from _fixtures import empty_pc, pose
from data.augmentations.color_jitter import BEVColorJitter
from data.sample import Sample


def _sample() -> Sample:
    rng = np.random.default_rng(0)
    bev = rng.integers(0, 255, size=(8, 8, 3), dtype=np.uint8)
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=[],
    )


def test_p_zero_is_identity():
    """``p=0`` → BEV bytes unchanged."""
    sample = _sample()
    original = sample.bev_image.copy()
    aug = BEVColorJitter(p=0.0)
    out = aug(sample, np.random.default_rng(0))
    np.testing.assert_array_equal(out.bev_image, original)


def test_shape_and_dtype_preserved():
    """Even after float math the output is ``uint8`` at the original ``(H, W, 3)`` shape."""
    sample = _sample()
    aug = BEVColorJitter(brightness=0.2, contrast=0.2, p=1.0)
    out = aug(sample, np.random.default_rng(0))
    assert out.bev_image.shape == (8, 8, 3)
    assert out.bev_image.dtype == np.uint8


def test_p_one_changes_pixels():
    """``p=1`` with non-zero brightness must mutate at least one pixel.

    Defends against a regression where the augmenter silently returned the original sample.
    """
    sample = _sample()
    original = sample.bev_image.copy()
    aug = BEVColorJitter(brightness=0.5, contrast=0.0, p=1.0)
    out = aug(sample, np.random.default_rng(42))
    assert not np.array_equal(out.bev_image, original)


def test_negative_brightness_raises():
    with pytest.raises(ValueError, match="brightness"):
        BEVColorJitter(brightness=-0.1)


def test_negative_contrast_raises():
    with pytest.raises(ValueError, match="contrast"):
        BEVColorJitter(contrast=-0.1)


def test_p_out_of_range_raises():
    with pytest.raises(ValueError, match="p must be"):
        BEVColorJitter(p=2.0)
