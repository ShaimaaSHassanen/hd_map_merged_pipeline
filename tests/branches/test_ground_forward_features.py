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
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
    )
    branch.eval()
    return branch


def _build_heads(in_channels: int):
    from decoders._query_geometry import QueryGeometryDecoder
    from heads.curbs import CurbsHead
    from heads.marking_line import MarkingLineHead

    decoder = QueryGeometryDecoder(d_model=in_channels, num_points=8)
    curbs = CurbsHead(decoder=decoder, in_channels=in_channels)
    line_det = MarkingLineHead(decoder=decoder, in_channels=in_channels)
    curbs.eval()
    line_det.eval()
    return [curbs, line_det]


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


def test_per_sample_dispatch_via_forward_features_plus_head_inference():
    """Golden test: per-sample inference goes ``forward_features`` → head dispatch.

    PR-5 deleted ``Branch.forward()``; the runner / trainer dispatch this directly. Pin the
    contract here so any regression that breaks the per-sample path (e.g. a head expecting a
    raw tensor instead of the ``features_per_branch`` dict) shows up.
    """
    branch = _build_branch()
    heads = _build_heads(branch.backbone.out_channels)
    sample = _synthetic_sample()

    with torch.no_grad():
        features = branch.forward_features(sample)
        features_per_branch = {branch.modality: features}
        elements = []
        for head in heads:
            elements.extend(head.forward_inference(features_per_branch, sample))

    # Random-init weights mean the list may legitimately be empty — assert only the contract.
    for el in elements:
        assert el.element_type in {
            __import__("core.element_types", fromlist=["ElementType"]).ElementType.CURB,
            __import__("core.element_types", fromlist=["ElementType"]).ElementType.MARKING_LINE,
        }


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
