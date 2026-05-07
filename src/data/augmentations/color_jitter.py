"""BEV color jitter — per-channel brightness + contrast perturbation.

Applies multiplicative brightness + contrast noise to the BEV's ``uint8`` channels. The
3DHD BEV is ``(intensity, max_z, min_z)`` in PNG channels — these are LiDAR-derived
features, not RGB camera pixels, so saturation / hue jitter doesn't apply (left to the
camera-modality augmenter when Phase 4 lands).

GT geometry is unaffected — only BEV pixel values change.
"""
from __future__ import annotations

import numpy as np

from data.augmentations.base import Augmenter
from data.sample import Sample


class BEVColorJitter(Augmenter):
    """Per-channel brightness + contrast jitter on the BEV ``uint8`` array.

    Args:
        brightness: Max brightness shift as a fraction of 255 (e.g. ``0.1`` adds up to ±25.5).
        contrast: Max contrast multiplier delta (e.g. ``0.1`` ranges in [0.9, 1.1]).
        p: Probability of firing on any given call.
    """

    name = "color_jitter"

    def __init__(
        self,
        brightness: float = 0.1,
        contrast: float = 0.1,
        p: float = 0.5,
    ) -> None:
        if brightness < 0:
            raise ValueError(f"brightness must be >= 0; got {brightness}")
        if contrast < 0:
            raise ValueError(f"contrast must be >= 0; got {contrast}")
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"p must be in [0, 1]; got {p}")
        self.brightness = float(brightness)
        self.contrast = float(contrast)
        self.p = float(p)

    def __call__(self, sample: Sample, rng: np.random.Generator) -> Sample:
        if rng.random() >= self.p:
            return sample
        bev = sample.bev_image.astype(np.float32)
        if self.brightness > 0:
            shift = rng.uniform(-self.brightness, self.brightness) * 255.0
            bev = bev + shift
        if self.contrast > 0:
            factor = 1.0 + rng.uniform(-self.contrast, self.contrast)
            mean = bev.mean(axis=(0, 1), keepdims=True)
            bev = (bev - mean) * factor + mean
        sample.bev_image = np.clip(bev, 0.0, 255.0).astype(np.uint8)
        return sample


__all__ = ["BEVColorJitter"]
