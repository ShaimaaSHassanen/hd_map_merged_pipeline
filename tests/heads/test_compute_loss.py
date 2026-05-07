"""Per-concrete-head ``compute_loss`` numerical sanity.

Each head is given a tiny synthetic feature map plus a ground-truth ``Sample`` carrying
elements of the head's element_type, and we assert the returned scalar loss is finite +
``requires_grad=True``.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from _fixtures import empty_pc, make_query_decoder, pose
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from data.sample import Sample
from heads.curbs import CurbsHead
from heads.marking_line import MarkingLineHead
from heads.marking_polygon import MarkingPolygonHead
from heads.road_topology import RoadTopologyHead


def _polyline_decoder(num_points: int = 8):
    return make_query_decoder(d_model=8, num_points=num_points)


def _polygon_decoder(num_points: int = 8):
    return make_query_decoder(d_model=8, num_points=num_points)


def _features(*, in_channels: int = 8, size: int = 4) -> torch.Tensor:
    torch.manual_seed(0)
    return torch.randn(1, in_channels, size, size)


def _sample_with_gt() -> Sample:
    """Sample with one in-crop element per element_type the heads need."""
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "high_curb"},
            ),
            MapElement(
                element_type=ElementType.MARKING_LINE,
                geometry=Polyline3D(points=np.array([[0.0, 1.0, 0.0], [3.0, 1.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "solid"},
            ),
            MapElement(
                element_type=ElementType.MARKING_POLYGON,
                geometry=Polygon3D(
                    points=np.array(
                        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]],
                        dtype=np.float64,
                    )
                ),
                attributes={"kind": "pedestrian_crossing"},
            ),
            MapElement(
                element_type=ElementType.LANE,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={},
            ),
        ],
    )


@pytest.mark.parametrize(
    "head",
    [
        CurbsHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2),
        MarkingLineHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2, classes=["solid"]),
        MarkingPolygonHead(decoder=_polygon_decoder(), in_channels=8, num_queries=4, num_attn_heads=2, classes=["pedestrian_crossing"]),
        RoadTopologyHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2),
    ],
    ids=["curbs", "marking_line", "marking_polygon", "road_topology"],
)
def test_compute_loss_returns_finite_scalar_with_grad(head):
    """Every head's ``compute_loss(features_per_branch, samples)`` returns a finite scalar."""
    head.train()
    sample = _sample_with_gt()
    features = _features()
    loss = head.compute_loss({"ground": features}, [sample])
    assert torch.is_tensor(loss)
    assert loss.shape == ()
    assert torch.isfinite(loss)
    assert loss.requires_grad


@pytest.mark.parametrize(
    "head",
    [
        CurbsHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2),
        MarkingLineHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2, classes=["solid"]),
        RoadTopologyHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2),
    ],
    ids=["curbs", "marking_line", "road_topology"],
)
def test_compute_loss_requires_gt(head):
    """Inference-only samples (``gt_elements=None``) raise — loss requires GT."""
    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=None,
    )
    with pytest.raises(ValueError):
        head.compute_loss({"ground": _features(in_channels=8)}, [sample])
