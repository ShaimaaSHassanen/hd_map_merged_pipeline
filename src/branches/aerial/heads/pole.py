"""Head 5: Pole-like Objects — detects vertical pole-shaped objects.

Covers the 3DHD ``Poles.json`` schema: lampposts, trees, bollards, pillars. The descriptor
encodes apex + base points (THMA's "yaw cannot be defined" rationale for using a generalized
descriptor instead of a bounding box).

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


@register_head("aerial_3d:pole")
class PoleHead(AerialHead):
    name = "pole"
    output_element_types = (ElementType.POLE,)

    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        raise NotImplementedError("PoleHead inference not implemented yet")

    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        if not sample.has_gt:
            raise ValueError("PoleHead.compute_loss requires sample.gt_elements")
        raise NotImplementedError("PoleHead loss not implemented yet")


__all__ = ["PoleHead"]
