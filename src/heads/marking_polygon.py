"""Polygon-marking detection + per-class classification head.

One head emits closed polygons for ground markings — pedestrian crossings, chevrons, and
the eight arrow variants. Independent per-class binary classifiers (no softmax coupling)
match the line-marking head's invariant: adding a class registers a new sub-module;
fine-tuning a class only updates its own weights.

3DHD ``cls`` → our ``kind`` (set by ``loaders/hd_map.py`` via the taxonomy):

- ``zebra_marking`` → ``pedestrian_crossing``
- ``shaded_area_marking`` → ``chevron``
- ``arrow_*`` → ``arrow_*`` (8 variants pass through unchanged)
- ``stop_line`` polygons are NOT here — they're promoted to ``MARKING_LINE`` polylines at
  parse time so the line-marking head handles them.
"""
from __future__ import annotations

from core.element_types import ElementType
from core.registry import register_head
from heads._bev_bases import BEVPolygonWithClassesQueryHead


_DEFAULT_POLYGON_CLASSES = [
    "pedestrian_crossing",
    "chevron",
    "arrow_left",
    "arrow_straight",
    "arrow_right",
    "arrow_straight_left",
    "arrow_straight_right",
    "arrow_deflection_left",
    "arrow_deflection_right",
    "arrow_left_right",
]


@register_head("head:marking_polygon")
class MarkingPolygonHead(BEVPolygonWithClassesQueryHead):
    name = "marking_polygon"
    output_element_types = (ElementType.MARKING_POLYGON,)
    element_type = ElementType.MARKING_POLYGON
    default_classes = _DEFAULT_POLYGON_CLASSES


__all__ = ["MarkingPolygonHead"]
