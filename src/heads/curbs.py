"""Curbs head — single binary detection of curbs (top-level :class:`QueryHead` form).

3DHD's ``Curbs.json`` has ``cls`` ∈ {``high_curb``, ``low_curb``}; we treat them as one curb
class (the original ``cls`` survives in ``attributes.cls`` for downstream consumers).

Loss: ``training.losses.dice_bce_loss`` (computed by ``GroundBranch.compute_loss_batch`` until
PR-4 lifts it into per-head dispatch). All forward / inference logic is inherited from
:class:`heads._bev_bases.BEVBinaryDetectorQueryHead`.
"""
from __future__ import annotations

from core.element_types import ElementType
from core.registry import register_head
from heads._bev_bases import BEVBinaryDetectorQueryHead


@register_head("head:curb")
class CurbsHead(BEVBinaryDetectorQueryHead):
    name = "curbs"
    output_element_types = (ElementType.CURB,)
    element_type = ElementType.CURB
    min_pixels = 200


__all__ = ["CurbsHead"]
