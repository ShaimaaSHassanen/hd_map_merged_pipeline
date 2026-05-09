"""``GroundBranch.bev_crop_size_px`` constructor validation + downsampled-feature shape.

The crop knob lets memory-tuned runs use a smaller BEV input (e.g. 512 instead of 1024).
The branch's ``forward_features_batch`` produces correspondingly smaller backbone features
that downstream heads consume directly — no per-pixel post-processing on the head side.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose

pytest.importorskip("transformers")

from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX


def _bev(image_size: int) -> np.ndarray:
    return np.random.default_rng(0).integers(0, 255, size=(image_size, image_size, 3), dtype=np.uint8)


def _bare_sample(image_size: int = BEV_SIZE_PX) -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=_bev(image_size),
        gt_elements=[],
    )


def test_default_crop_matches_bev_size_px():
    """``bev_crop_size_px`` defaults to ``BEV_SIZE_PX`` — regression guard."""
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401

    branch = GroundBranch(backbone_variant="MiT-B0", backbone_pretrained=False)
    assert branch.bev_crop_size_px == BEV_SIZE_PX


def test_smaller_crop_produces_smaller_feature_map():
    """A 256-input + 128 crop yields ``(B, C, 128/4, 128/4)`` = ``(B, C, 32, 32)`` backbone features.

    The crop dimension is the *input* size; the backbone returns features at stride-4
    (SegFormer's natural fused resolution), so the spatial output is ``crop / 4``. See
    [src/branches/ground/backbone.py](../../src/branches/ground/backbone.py) for the
    rationale (no input-resolution upsample for query-based heads).
    """
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401

    branch = GroundBranch(
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
        bev_crop_size_px=128,
    )
    branch.eval()
    sample = _bare_sample(image_size=256)
    with torch.no_grad():
        features = branch.forward_features_batch([sample])
    assert features.shape[-2:] == (32, 32)  # 128 input / 4 stride


def test_validation_rejects_out_of_range_crop():
    """``bev_crop_size_px`` must be in ``(0, BEV_SIZE_PX]`` — both bounds are guarded."""
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401

    for bad in (BEV_SIZE_PX * 2, 0):
        with pytest.raises(ValueError):
            GroundBranch(
                backbone_variant="MiT-B0",
                backbone_pretrained=False,
                bev_crop_size_px=bad,
            )
