"""Head 1: Lane Marking Types — detects lane lines in the BEV image and emits polylines.

Skeleton: implementation deferred. See [../README.md](../README.md).
"""
from __future__ import annotations

from typing import Any

import torch

from branches.ground.heads.base import GroundHead
from core.element import MapElement
from core.element_types import ElementType
from core.registry import register_head
from data.sample import Sample


@register_head("ground_2_5d:lane_marking")
class LaneMarkingHead(GroundHead):
    name = "lane_marking"
    output_element_types = (ElementType.LANE_MARKING,)

    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        raise NotImplementedError("LaneMarkingHead inference not implemented yet")

    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        if not sample.has_gt:
            raise ValueError("LaneMarkingHead.compute_loss requires sample.gt_elements")
        raise NotImplementedError("LaneMarkingHead loss not implemented yet")


__all__ = ["LaneMarkingHead"]
