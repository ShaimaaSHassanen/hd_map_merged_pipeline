"""Single-sample inference path: ``GroundBranch.forward_features`` + per-head ``forward_inference``.

PR-5 deleted ``Branch.forward()`` — the runner / trainer dispatch builds
``features_per_branch`` and calls each head's ``forward_inference`` directly. This test
mirrors that path on a synthetic sample and asserts the list-of-MapElement contract.
"""
import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose
from data.sample import Sample

pytest.importorskip("transformers")


def _synthetic_sample() -> Sample:
    """Production-style sample (gt_elements=None) with a 1024x1024 random BEV."""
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


def test_ground_branch_inference_dispatch_returns_list_of_map_elements():
    """Mirror the runner's per-sample dispatch: features → head.forward_inference → MapElement list.

    Random-init MiT-B0 weights mean the list may be empty (heads aren't calibrated) —
    that's fine; the load-bearing assertion is the return-type contract.
    """
    from branches.ground.branch import GroundBranch
    from core.element import MapElement
    from core.element_types import ElementType
    from decoders._query_geometry import QueryGeometryDecoder
    from heads.curbs import CurbsHead
    from heads.marking_line import MarkingLineHead
    import branches.ground  # noqa: F401  (registry side-effects)

    torch.manual_seed(0)
    branch = GroundBranch(backbone_variant="MiT-B0", backbone_pretrained=False)
    branch.eval()
    decoder = QueryGeometryDecoder(d_model=branch.backbone.out_channels, num_points=8)
    curbs = CurbsHead(decoder=decoder, in_channels=branch.backbone.out_channels)
    line_det = MarkingLineHead(decoder=decoder, in_channels=branch.backbone.out_channels)
    curbs.eval()
    line_det.eval()

    sample = _synthetic_sample()
    with torch.no_grad():
        features = branch.forward_features(sample)
        features_per_branch = {branch.modality: features}
        elements = list(curbs.forward_inference(features_per_branch, sample)) + list(
            line_det.forward_inference(features_per_branch, sample)
        )

    assert isinstance(elements, list)
    for el in elements:
        assert isinstance(el, MapElement)
        assert el.element_type in {ElementType.CURB, ElementType.MARKING_LINE}
