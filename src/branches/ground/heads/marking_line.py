"""Marking-line detect-then-classify head pair.

Two registered heads sharing the SegFormer backbone's features:
- ``ground_2_5d:marking_line_detector`` — binary "any line-marking pixel?" detector
  (``BinaryDetectorHead``). Loss: ``training.losses.dice_bce_loss``.
- ``ground_2_5d:marking_line_classifier`` — per-class binary classifiers with **independent**
  weights (``PerClassClassifierHead``). Loss: ``training.losses.masked_per_class_bce`` (gated
  by the detector's *target* mask so background pixels don't flood the gradient).

3DHD ``cls`` → our ``kind`` (set by ``loaders/hd_map.py`` via the taxonomy):
- ``solid_line`` → ``solid``
- ``dashed_line`` → ``dashed``
- ``stop_line`` → ``stop_line`` (3DHD stores it as a polygon; the taxonomy promotes it to a
  centerline polyline at parse time so the line detector handles it).
"""
from __future__ import annotations

from branches.ground.heads.base import BinaryDetectorHead, PerClassClassifierHead
from core.element_types import ElementType
from core.registry import register_head


@register_head("ground_2_5d:marking_line_detector")
class MarkingLineDetector(BinaryDetectorHead):
    name = "marking_line_detector"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    min_pixels = 80


@register_head("ground_2_5d:marking_line_classifier")
class MarkingLineClassifier(PerClassClassifierHead):
    name = "marking_line_classifier"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    default_classes = ["solid", "dashed", "stop_line"]
    min_pixels = 40


__all__ = ["MarkingLineClassifier", "MarkingLineDetector"]
