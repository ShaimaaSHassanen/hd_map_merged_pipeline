"""Curbs head — single binary detection of curbs.

3DHD's ``Curbs.json`` has ``cls`` ∈ {``high_curb``, ``low_curb``}; we treat them as one curb
class (the original ``cls`` survives in ``attributes.cls`` for downstream consumers).

Loss: ``training.losses.dice_bce_loss``. All forward / inference logic is inherited from
:class:`BinaryDetectorHead`.
"""
from __future__ import annotations

from branches.ground.heads.base import BinaryDetectorHead
from core.element_types import ElementType
from core.registry import register_head


@register_head("ground_2_5d:curbs")
class CurbsHead(BinaryDetectorHead):
    name = "curbs"
    output_element_types = (ElementType.CURB,)
    element_type = ElementType.CURB
    min_pixels = 200


__all__ = ["CurbsHead"]
