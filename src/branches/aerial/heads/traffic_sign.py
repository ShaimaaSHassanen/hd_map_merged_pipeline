"""Head 4: Traffic Sign Detection — detects vertically-stacked traffic signs.

Skeleton — see [../README.md](../README.md). When implemented, this is the head that benefits
most from the 3D backbone (3DHDNet's whole reason d'être was sign-stack disambiguation).
"""
from __future__ import annotations

from typing import Any

import torch

from branches.aerial.heads.base import AerialHead
from core.element import MapElement
from core.element_types import ElementType
from core.registry import register_head
from data.sample import Sample


@register_head("aerial_3d:traffic_sign")
class TrafficSignHead(AerialHead):
    name = "traffic_sign"
    output_element_types = (ElementType.TRAFFIC_SIGN,)

    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        raise NotImplementedError("TrafficSignHead inference not implemented yet")

    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        if not sample.has_gt:
            raise ValueError("TrafficSignHead.compute_loss requires sample.gt_elements")
        raise NotImplementedError("TrafficSignHead loss not implemented yet")


__all__ = ["TrafficSignHead"]
