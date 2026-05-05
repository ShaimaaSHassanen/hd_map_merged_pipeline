"""Head 3: Stop Lines & Zebra Crossings — detects polygon ground markings.

Skeleton — see [../README.md](../README.md).
"""
from __future__ import annotations

from typing import Any

import torch

from branches.ground.heads.base import GroundHead
from core.element import MapElement
from core.element_types import ElementType
from core.registry import register_head
from data.sample import Sample


@register_head("ground_2_5d:stop_line_zebra")
class StopLineZebraHead(GroundHead):
    name = "stop_line_zebra"
    output_element_types = (ElementType.STOP_LINE, ElementType.ZEBRA_CROSSING)

    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        raise NotImplementedError("StopLineZebraHead inference not implemented yet")

    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        if not sample.has_gt:
            raise ValueError("StopLineZebraHead.compute_loss requires sample.gt_elements")
        raise NotImplementedError("StopLineZebraHead loss not implemented yet")


__all__ = ["StopLineZebraHead"]
