"""End-to-end smoke for GroundBranch + top-level heads — backbone forward + per-head losses.

Uses MiT-B0 (small) without ImageNet weights to keep the test offline + fast. Real training
should use MiT-B2 with `pretrained=True`. PR-5 made heads top-level: this test pairs the
branch with two heads via the trainer's ``compute_batch_losses`` dispatch path instead of
the deleted ``GroundBranch.compute_loss_batch``.
"""
import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose
from data.sample import Sample

# transformers is installed in the conda env (`hdmp`); skip the test if not present so the rest
# of the suite stays runnable in environments without it.
transformers = pytest.importorskip("transformers")


def _synthetic_sample(image_size: int = 256) -> Sample:
    """Sample with a simple horizontal solid line at the BEV center."""
    from core.element import MapElement
    from core.element_types import ElementType
    from core.geometry import Polyline3D

    rng = np.random.default_rng(0)
    bev = rng.integers(0, 255, size=(image_size, image_size, 3), dtype=np.uint8)
    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[-3.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={"kind": "solid"},
    )
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=[el],
    )


def test_ground_branch_forward_features_batch_shape():
    """``forward_features_batch`` produces a ``(B, C, S/4, S/4)`` SegFormer feature map.

    The backbone returns features at SegFormer's natural stride-4 fused resolution. See
    [src/branches/ground/backbone.py](../../src/branches/ground/backbone.py) for rationale.
    """
    from branches.ground.branch import GroundBranch
    # Trigger head registry side-effects.
    import branches.ground  # noqa: F401

    branch = GroundBranch(
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
        bev_crop_size_px=256,
    )
    branch.eval()

    samples = [_synthetic_sample(image_size=256) for _ in range(2)]
    with torch.no_grad():
        features = branch.forward_features_batch(samples)
    assert features.shape[0] == 2
    assert features.shape[1] == branch.backbone.out_channels
    assert features.shape[-2:] == (64, 64)  # 256 input / 4 stride


def test_per_head_compute_loss_decreases_after_a_step():
    """One Adam step on a synthetic sample reduces the total per-head loss.

    Uses the new feature-centric dispatch directly: build features once, call each head's
    ``compute_loss(features_per_branch, samples)`` — same path the trainer takes.
    """
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401  (registry side-effects)
    from heads.marking_line import MarkingLineHead

    image_size = 256
    sample = _synthetic_sample(image_size=image_size)
    from loaders.bev_image import BEV_SIZE_PX
    bev_full = np.random.default_rng(0).integers(0, 255, size=(BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    sample = Sample(
        sample_pose=sample.sample_pose,
        point_cloud=sample.point_cloud,
        voxel_grid=None,
        bev_image=bev_full,
        gt_elements=sample.gt_elements,
    )

    from decoders._query_geometry import QueryGeometryDecoder

    branch = GroundBranch(backbone_variant="MiT-B0", backbone_pretrained=False)
    decoder = QueryGeometryDecoder(d_model=branch.backbone.out_channels, num_points=8)
    head = MarkingLineHead(
        decoder=decoder,
        in_channels=branch.backbone.out_channels,
        classes=["solid"],
        num_queries=8,
    )
    branch.train()
    head.train()
    decoder.train()
    params = list(branch.parameters()) + list(head.parameters()) + list(decoder.parameters())
    optimizer = torch.optim.Adam(params, lr=1e-3)

    def _losses() -> torch.Tensor:
        features = branch.forward_features_batch([sample])
        features_per_branch = {branch.modality: features}
        return head.compute_loss(features_per_branch, [sample])

    total0 = _losses()
    assert torch.isfinite(total0)
    optimizer.zero_grad()
    total0.backward()
    optimizer.step()

    total1 = _losses()
    assert torch.isfinite(total1)
    assert total1.item() < total0.item(), f"loss did not decrease: {total0.item()} → {total1.item()}"
