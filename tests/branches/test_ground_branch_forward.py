"""Single-sample inference for ``GroundBranch.forward``.

The smoke test only exercises ``forward_batch`` + ``compute_loss_batch``. This test closes that
gap by calling ``branch.forward(synthetic_sample)`` and asserting it returns ``list[MapElement]``
with each element flowing through the right element_type. Random-init MiT-B0 weights mean the
list may be empty (heads aren't calibrated) — that's fine; the load-bearing assertion is the
return-type contract.
"""
import numpy as np
import pytest
import torch

from data.point_cloud import PointCloud
from data.sample import Sample
from loaders.split_index import SamplePose

pytest.importorskip("transformers")


def _empty_pc() -> PointCloud:
    return PointCloud(
        x=np.zeros(0), y=np.zeros(0), z=np.zeros(0),
        intensity=np.zeros(0, dtype=np.float32), is_ground=np.zeros(0, dtype=bool),
        frame="vrf",
    )


def _synthetic_sample() -> Sample:
    """Production-style sample (gt_elements=None) with a 1024x1024 random BEV."""
    from loaders.bev_image import BEV_SIZE_PX

    rng = np.random.default_rng(0)
    pose = SamplePose(
        sample_id=1, run_name="T", lat=0.0, lon=0.0, alt=0.0, yaw_deg=0.0,
        x_utm=0.0, y_utm=0.0, bev_path=None,
    )
    bev = rng.integers(0, 255, size=(BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    return Sample(
        sample_pose=pose,
        point_cloud=_empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=None,
    )


def test_ground_branch_forward_returns_list_of_map_elements():
    """``branch.forward(sample)`` returns a list of MapElement; types come from registered heads."""
    from branches.ground.branch import GroundBranch
    from core.element import MapElement
    from core.element_types import ElementType
    import branches.ground  # noqa: F401  (registry side-effects)

    torch.manual_seed(0)
    branch = GroundBranch(
        enabled_heads=["curbs", "marking_line_detector"],
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
    )
    branch.eval()

    sample = _synthetic_sample()
    with torch.no_grad():
        elements = branch.forward(sample)

    assert isinstance(elements, list)
    for el in elements:
        assert isinstance(el, MapElement)
        # Both enabled heads emit ground types only.
        assert el.element_type in {ElementType.CURB, ElementType.MARKING_LINE}
