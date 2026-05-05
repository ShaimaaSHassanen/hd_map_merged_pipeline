"""End-to-end smoke for GroundBranch — backbone forward + per-head losses on synthetic data.

Uses MiT-B0 (small) without ImageNet weights to keep the test offline + fast. Real training
should use MiT-B2 with `pretrained=True`.
"""
import numpy as np
import pytest
import torch

from data.point_cloud import PointCloud
from data.sample import Sample
from loaders.split_index import SamplePose

# transformers is installed in the conda env (`hdmp`); skip the test if not present so the rest
# of the suite stays runnable in environments without it.
transformers = pytest.importorskip("transformers")


def _empty_pc() -> PointCloud:
    return PointCloud(
        x=np.zeros(0), y=np.zeros(0), z=np.zeros(0),
        intensity=np.zeros(0, dtype=np.float32), is_ground=np.zeros(0, dtype=bool),
        frame="vrf",
    )


def _synthetic_sample(image_size: int = 256) -> Sample:
    """Sample with a simple horizontal solid line at the BEV center."""
    from core.element import MapElement
    from core.element_types import ElementType
    from core.geometry import Polyline3D

    pose = SamplePose(
        sample_id=1, run_name="T", lat=0.0, lon=0.0, alt=0.0, yaw_deg=0.0,
        x_utm=0.0, y_utm=0.0, bev_path=None,
    )
    # Synthetic BEV — random pixels so the backbone has signal.
    rng = np.random.default_rng(0)
    bev = rng.integers(0, 255, size=(image_size, image_size, 3), dtype=np.uint8)
    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[-3.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={"kind": "solid"},
    )
    return Sample(
        sample_pose=pose,
        point_cloud=_empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=[el],
    )


def test_ground_branch_forward_batch_shape():
    """The backbone + heads forward on a batched BEV produces the expected logit shapes."""
    from branches.ground.branch import GroundBranch
    # Trigger head registry side-effects.
    import branches.ground  # noqa: F401

    branch = GroundBranch(
        enabled_heads=[
            "marking_line_detector",
            "marking_line_classifier",
        ],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
        head_kwargs={"marking_line_classifier": {"classes": ["solid", "dashed"]}},
    )
    branch.eval()

    bev = torch.randn(2, 3, 256, 256)  # 2 samples, smaller than 1024 to keep the test fast
    out = branch.forward_batch(bev)

    assert out["marking_line_detector"].shape == (2, 1, 256, 256)
    assert "marking_line_classifier" in out
    assert set(out["marking_line_classifier"].keys()) == {"solid", "dashed"}
    for cls_logits in out["marking_line_classifier"].values():
        assert cls_logits.shape == (2, 1, 256, 256)


def test_ground_branch_compute_loss_decreases_after_a_step():
    """One Adam step on a synthetic sample reduces the total loss."""
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401  (registry side-effects)

    # Tiny image to keep the test fast — must match the BEV the sample carries.
    image_size = 256
    sample = _synthetic_sample(image_size=image_size)

    # Override BEV constants for this synthetic test by patching the rasterizer's defaults via
    # passing the size through. Easier: just ensure the synthetic BEV matches BEV_SIZE_PX.
    # We override the sample's bev_image to the right shape.
    from loaders.bev_image import BEV_SIZE_PX
    bev_full = np.random.default_rng(0).integers(0, 255, size=(BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    sample = Sample(
        sample_pose=sample.sample_pose,
        point_cloud=sample.point_cloud,
        voxel_grid=None,
        bev_image=bev_full,
        gt_elements=sample.gt_elements,
    )

    branch = GroundBranch(
        enabled_heads=["marking_line_detector", "marking_line_classifier"],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
        head_kwargs={"marking_line_classifier": {"classes": ["solid"]}},
    )
    branch.train()
    optimizer = torch.optim.Adam(branch.parameters(), lr=1e-3)

    # First loss
    losses0 = branch.compute_loss_batch([sample])
    total0 = sum(losses0.values())
    assert torch.isfinite(total0)

    optimizer.zero_grad()
    total0.backward()
    optimizer.step()

    # Same sample, second pass — total loss should decrease (deterministic forward).
    losses1 = branch.compute_loss_batch([sample])
    total1 = sum(losses1.values())
    assert torch.isfinite(total1)
    assert total1.item() < total0.item(), f"loss did not decrease: {total0.item()} → {total1.item()}"
