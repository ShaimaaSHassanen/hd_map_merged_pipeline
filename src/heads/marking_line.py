"""Marking-line detect-then-classify head pair (top-level :class:`QueryHead` form).

Two registered heads sharing the SegFormer backbone's features:

- ``head:marking_line:detector`` — binary "any line-marking pixel?" detector
  (:class:`heads._bev_bases.BEVBinaryDetectorQueryHead`). Loss:
  ``training.losses.dice_bce_loss``.
- ``head:marking_line:classifier`` — per-class binary classifiers with **independent**
  weights (:class:`heads._bev_bases.BEVPerClassClassifierQueryHead`). Loss:
  ``training.losses.masked_per_class_bce`` (gated by the detector's *target* mask so
  background pixels don't flood the gradient).

3DHD ``cls`` → our ``kind`` (set by ``loaders/hd_map.py`` via the taxonomy):

- ``solid_line`` → ``solid``
- ``dashed_line`` → ``dashed``
- ``stop_line`` → ``stop_line`` (3DHD stores it as a polygon; the taxonomy promotes it to a
  centerline polyline at parse time so the line detector handles it).
"""
from __future__ import annotations

from core.element_types import ElementType
from core.registry import register_head
from heads._bev_bases import BEVBinaryDetectorQueryHead, BEVPerClassClassifierQueryHead


@register_head("head:marking_line:detector")
class MarkingLineDetectorHead(BEVBinaryDetectorQueryHead):
    name = "marking_line_detector"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    min_pixels = 80


@register_head("head:marking_line:classifier")
class MarkingLineClassifierHead(BEVPerClassClassifierQueryHead):
    name = "marking_line_classifier"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    default_classes = ["solid", "dashed", "stop_line"]
    min_pixels = 40


__all__ = ["MarkingLineClassifierHead", "MarkingLineDetectorHead"]
