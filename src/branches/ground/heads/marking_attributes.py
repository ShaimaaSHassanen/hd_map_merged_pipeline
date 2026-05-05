"""Head 2: Marking Attributes / Color — classifies attributes (color, dashed/solid) per polyline.

Typically conditioned on lane-marking outputs. Skeleton only — see [../README.md](../README.md).
"""
from __future__ import annotations

from typing import Any

import torch

from branches.ground.heads.base import GroundHead
from core.element import MapElement
from core.element_types import ElementType
from core.registry import register_head
from data.sample import Sample


@register_head("ground_2_5d:marking_attributes")
class MarkingAttributesHead(GroundHead):
    name = "marking_attributes"
    output_element_types = (ElementType.LANE_MARKING, ElementType.MARKING_POLYGON)

    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        raise NotImplementedError("MarkingAttributesHead inference not implemented yet")

    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        if not sample.has_gt:
            raise ValueError("MarkingAttributesHead.compute_loss requires sample.gt_elements")
        raise NotImplementedError("MarkingAttributesHead loss not implemented yet")


__all__ = ["MarkingAttributesHead"]
