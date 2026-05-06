"""Marking-polygon detect-then-classify head pair (top-level :class:`QueryHead` form).

Two registered heads sharing the SegFormer backbone's features:

- ``head:marking_polygon:detector`` — binary "any polygon-marking pixel?" detector
  (:class:`heads._bev_bases.BEVBinaryDetectorQueryHead`). Loss:
  ``training.losses.dice_bce_loss``.
- ``head:marking_polygon:classifier`` — per-class binary classifiers with independent
  weights (:class:`heads._bev_bases.BEVPerClassClassifierQueryHead`). Loss:
  ``training.losses.masked_per_class_bce``.

3DHD ``cls`` → our ``kind`` (set by ``loaders/hd_map.py`` via the taxonomy):

- ``zebra_marking`` → ``pedestrian_crossing``
- ``shaded_area_marking`` → ``chevron``
- ``arrow_*`` → ``arrow_*`` (8 variants pass through unchanged)
- ``stop_line`` polygons are NOT here — they're promoted to MARKING_LINE polylines at parse
  time so the line detector handles them.
"""
from __future__ import annotations

from core.element_types import ElementType
from core.registry import register_head
from heads._bev_bases import BEVBinaryDetectorQueryHead, BEVPerClassClassifierQueryHead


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


@register_head("head:marking_polygon:detector")
class MarkingPolygonDetectorHead(BEVBinaryDetectorQueryHead):
    name = "marking_polygon_detector"
    output_element_types = (ElementType.MARKING_POLYGON,)
    element_type = ElementType.MARKING_POLYGON
    min_pixels = 80


@register_head("head:marking_polygon:classifier")
class MarkingPolygonClassifierHead(BEVPerClassClassifierQueryHead):
    name = "marking_polygon_classifier"
    output_element_types = (ElementType.MARKING_POLYGON,)
    element_type = ElementType.MARKING_POLYGON
    default_classes = _DEFAULT_POLYGON_CLASSES
    min_pixels = 40


__all__ = ["MarkingPolygonClassifierHead", "MarkingPolygonDetectorHead"]
