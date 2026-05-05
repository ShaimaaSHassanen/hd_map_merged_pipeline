"""Head 6: Construction Obstacles — cones, delineators, fences, reflectors.

Covers the 3DHD ``CS_Obstacles_{Point,Line}.json`` and ``Construction_Sites.json`` schemas. Mixed
geometry types (point obstacles, line/polyline obstacles, polygon site outlines).

Skeleton — see [../README.md](../README.md).
"""
from __future__ import annotations

from typing import Any

import torch

from branches.aerial.heads.base import AerialHead
from core.element import MapElement
from core.element_types import ElementType
from core.registry import register_head
from data.sample import Sample


@register_head("aerial_3d:construction")
class ConstructionHead(AerialHead):
    name = "construction"
    output_element_types = (ElementType.CONSTRUCTION_OBSTACLE, ElementType.CONSTRUCTION_SITE)

    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        raise NotImplementedError("ConstructionHead inference not implemented yet")

    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        if not sample.has_gt:
            raise ValueError("ConstructionHead.compute_loss requires sample.gt_elements")
        raise NotImplementedError("ConstructionHead loss not implemented yet")


__all__ = ["ConstructionHead"]
