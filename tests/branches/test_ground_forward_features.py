"""``GroundBranch.forward_features`` contract + parity with ``forward()``.

PR-2 of Phase 1 split ``forward()`` into a feature-extraction step (``forward_features``) plus
the inherited head-dispatch loop. This test pins the refactor: the new path must return the
same ``MapElement`` list as the original combined ``forward()`` would have, on a fixed seed.

The golden behaviour comes from running the *same* code path twice (the inherited
``Branch.forward`` *is* ``forward_features`` + per-head dispatch); what the test really asserts
is the shape contract — ``forward_features`` returns a 4-D tensor sized
``(1, C, S, S)`` with ``S = bev_crop_size_px`` — and that calling each head's
``forward_inference(features, sample)`` reproduces ``branch.forward(sample)``.
"""
import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose
from data.sample import Sample

pytest.importorskip("transformers")


def _synthetic_sample() -> Sample:
    from loaders.bev_image import BEV_SIZE_PX

    rng = np.random.default_rng(0)
    bev = rng.integers(0, 255, size=(BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=None,
    )


def _build_branch():
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401

    torch.manual_seed(0)
    branch = GroundBranch(
        enabled_heads=["head:curb", "head:marking_line:detector"],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
    )
    branch.eval()
    return branch


def test_forward_features_returns_4d_tensor_with_expected_shape():
    """``forward_features(sample)`` returns ``(1, C, S, S)`` where ``S=bev_crop_size_px``."""
    branch = _build_branch()
    sample = _synthetic_sample()

    with torch.no_grad():
        features = branch.forward_features(sample)

    assert isinstance(features, torch.Tensor)
    assert features.ndim == 4
    assert features.shape[0] == 1
    assert features.shape[1] == branch.backbone.out_channels
    assert features.shape[2] == branch.bev_crop_size_px
    assert features.shape[3] == branch.bev_crop_size_px


def test_forward_features_batch_stacks_along_batch_dim():
    """``forward_features_batch([s1, s2, s3])`` returns ``(3, C, S, S)``."""
    branch = _build_branch()
    samples = [_synthetic_sample() for _ in range(3)]

    with torch.no_grad():
        features = branch.forward_features_batch(samples)

    assert features.shape == (3, branch.backbone.out_channels, branch.bev_crop_size_px, branch.bev_crop_size_px)


def test_forward_matches_forward_features_plus_heads():
    """Golden test: ``branch.forward(sample)`` == manual ``forward_features`` + per-head loop.

    Locks in the refactor: anything that splits these two paths apart (e.g. accidentally
    re-cropping, double-running the backbone, or shuffling head order) shows up as a divergence
    in the ``MapElement`` list.
    """
    branch = _build_branch()
    sample = _synthetic_sample()

    with torch.no_grad():
        via_forward = branch.forward(sample)
        features = branch.forward_features(sample)
        # PR-3b: heads consume a ``features_per_branch`` dict keyed by ``branch.modality``.
        features_per_branch = {branch.modality: features}
        via_split = []
        for head in branch.heads.values():
            via_split.extend(head.forward_inference(features_per_branch, sample))

    assert len(via_forward) == len(via_split)
    for a, b in zip(via_forward, via_split):
        assert a.element_type is b.element_type
        np.testing.assert_array_equal(a.geometry.points, b.geometry.points)


def test_forward_features_batch_first_sample_matches_single():
    """Single-sample ``forward_features`` agrees with ``forward_features_batch[:1]``.

    Catches regressions where the batched path applies a different transform to its inputs.
    """
    branch = _build_branch()
    sample = _synthetic_sample()

    with torch.no_grad():
        single = branch.forward_features(sample)
        batched = branch.forward_features_batch([sample])

    torch.testing.assert_close(single, batched, rtol=0.0, atol=0.0)
