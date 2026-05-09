"""``GroundBranch.forward_features`` contract + parity with ``forward()``.

The branch returns a 4-D tensor ``(1, C, S/4, S/4)`` at SegFormer's natural stride-4 fused
resolution (``S = bev_crop_size_px``). Query-based heads cross-attend over the flattened
spatial extent — emitting at input resolution would multiply the attention-matrix size by
256 with no information gain. See [src/branches/ground/backbone.py](../../src/branches/ground/backbone.py)
for the rationale.

What the tests pin: the shape contract (stride-4), batch parity (single == batch[:1]), and
that head dispatch (``head.forward_inference(features, sample)``) consumes the stride-4
features correctly.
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
    """``forward_features(sample)`` returns ``(1, C, S/4, S/4)`` — stride-4 of ``S=bev_crop_size_px``."""
    branch = _build_branch()
    sample = _synthetic_sample()

    with torch.no_grad():
        features = branch.forward_features(sample)

    expected_h = branch.bev_crop_size_px // 4
    expected_w = branch.bev_crop_size_px // 4
    assert isinstance(features, torch.Tensor)
    assert features.ndim == 4
    assert features.shape[0] == 1
    assert features.shape[1] == branch.backbone.out_channels
    assert features.shape[2] == expected_h
    assert features.shape[3] == expected_w


def test_forward_features_batch_stacks_along_batch_dim():
    """``forward_features_batch([s1, s2, s3])`` returns ``(3, C, S/4, S/4)``."""
    branch = _build_branch()
    samples = [_synthetic_sample() for _ in range(3)]

    with torch.no_grad():
        features = branch.forward_features_batch(samples)

    expected_h = branch.bev_crop_size_px // 4
    expected_w = branch.bev_crop_size_px // 4
    assert features.shape == (3, branch.backbone.out_channels, expected_h, expected_w)


def test_forward_features_does_not_upsample_to_input_resolution():
    """Regression: the backbone must NOT return features at input resolution.

    A vestigial ``F.interpolate(..., size=bev.shape[-2:])`` was left over from Phase 0's
    dense-mask heads (which needed pixel-aligned features for per-pixel BCE). Phase 1's
    query-based heads cross-attend over the flattened spatial extent — at input resolution
    the attention matrix grows 256× (e.g. for a 512×512 input: 16k → 262k tokens, 26 MB →
    419 MB per head per attention call). The fix returns features at stride-4 by default;
    this regression catches a re-introduction of the input-res upsample.

    Pins: feature H,W must be ≤ ``bev_crop_size_px / 2`` (a tight bound for stride-4 — leaves
    headroom in case the backbone is later parameterized to stride-2; rejects any path that
    returns at full input resolution).
    """
    branch = _build_branch()
    sample = _synthetic_sample()

    with torch.no_grad():
        features = branch.forward_features(sample)

    half_input = branch.bev_crop_size_px // 2
    assert features.shape[2] <= half_input, (
        f"feature H={features.shape[2]} > S/2={half_input}; backbone is upsampling toward "
        "input resolution again — see regression test docstring + backbone.py rationale."
    )
    assert features.shape[3] <= half_input, (
        f"feature W={features.shape[3]} > S/2={half_input}; backbone is upsampling toward "
        "input resolution again — see regression test docstring + backbone.py rationale."
    )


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
