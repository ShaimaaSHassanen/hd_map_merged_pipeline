"""Line-marking detection + per-class classification head.

One head emits both **what** line markings are present (presence per query) and **what kind**
each one is (per-class binary logits per query). Independent per-class binary classifiers
preserve the no-softmax-coupling invariant: adding a new class registers a new sub-module
and fine-tuning a class only updates its own weights.

3DHD ``cls`` → our ``kind`` (set by ``loaders/hd_map.py`` via the taxonomy):

- ``solid_line`` → ``solid``
- ``dashed_line`` → ``dashed``
- ``stop_line`` → ``stop_line`` (3DHD stores it as a polygon; the taxonomy promotes it to a
  centerline polyline at parse time so this head handles it).
"""
from __future__ import annotations

from core.element_types import ElementType
from core.registry import register_head
from heads._bev_bases import BEVPolylineWithClassesQueryHead


@register_head("head:marking_line")
class MarkingLineHead(BEVPolylineWithClassesQueryHead):
    name = "marking_line"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    default_classes = ["solid", "dashed", "stop_line"]


__all__ = ["MarkingLineHead"]
