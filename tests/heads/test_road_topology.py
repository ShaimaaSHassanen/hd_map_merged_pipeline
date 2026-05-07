"""``RoadTopologyHead`` query-based pin: presence-saturated queries emit ``LANE`` + ``RELATION``.

The head's lane queries decode (presence, polyline_control_points). When presence-logits
are biased high enough that every query fires, the per-sample inference output should
contain ``LANE`` elements (one per query) plus any ``RELATION`` elements derived from
endpoint pairing. Both element types must carry ``SourceInfo.branch=""`` per the
modality-agnostic head contract.
"""
from __future__ import annotations

import numpy as np
import torch

from _fixtures import empty_pc, make_query_decoder, pose
from core.element import MapElement
from core.element_types import ElementType
from data.sample import Sample
from heads.road_topology import RoadTopologyHead


def _polyline_decoder():
    return make_query_decoder(d_model=8, num_points=8)


def _bare_sample() -> Sample:
    return Sample(
        sample_pose=pose(x_utm=100.0, y_utm=200.0, yaw_deg=0.0),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=None,
    )


def _features(in_channels: int = 8, size: int = 4) -> torch.Tensor:
    torch.manual_seed(0)
    return torch.randn(1, in_channels, size, size)


def _saturate_presence(head: RoadTopologyHead) -> None:
    """Bias the presence head so every query fires above ``presence_threshold``."""
    with torch.no_grad():
        head.decoder.presence_head.bias.fill_(100.0)


def test_road_topology_emits_lane_elements_when_queries_fire():
    """Saturating presence makes every query emit a ``LANE`` element."""
    head = RoadTopologyHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    _saturate_presence(head)
    sample = _bare_sample()
    features = _features()
    with torch.no_grad():
        elements = head.forward_inference({"ground": features}, sample)
    lane_count = sum(1 for el in elements if el.element_type is ElementType.LANE)
    assert lane_count == head.num_queries


def test_road_topology_source_info_leaves_branch_unset_for_dispatcher_to_stamp():
    """Heads emit ``SourceInfo.branch=""``; the dispatcher post-stamps the owning branch."""
    head = RoadTopologyHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    _saturate_presence(head)
    sample = _bare_sample()
    features = _features()
    with torch.no_grad():
        elements = head.forward_inference({"ground": features}, sample)
    assert len(elements) >= 1
    for el in elements:
        assert isinstance(el, MapElement)
        assert el.source.branch == ""
        assert el.source.head == head.name
        assert el.source.sample_id == sample.key
