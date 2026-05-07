"""Curb detection head — single-class polyline detection over fused features.

3DHD's ``Curbs.json`` carries ``cls`` ∈ {``high_curb``, ``low_curb``}; we treat them as a
single curb class. The original ``cls`` survives in ``attributes.cls`` for downstream
consumers that want to distinguish.

The head holds 50 learnable curb-query tokens that cross-attend to ground-modality features
and decode to (presence, polyline_control_points). Inference emits one
:class:`MapElement` per query whose presence-probability exceeds ``presence_threshold``,
with the predicted control points back-projected from vehicle frame to UTM.
"""
from __future__ import annotations

from core.element_types import ElementType
from core.registry import register_head
from heads._bev_bases import BEVPolylineQueryHead


@register_head("head:curb")
class CurbsHead(BEVPolylineQueryHead):
    name = "curbs"
    output_element_types = (ElementType.CURB,)
    element_type = ElementType.CURB


__all__ = ["CurbsHead"]
