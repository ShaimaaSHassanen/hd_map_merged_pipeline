"""Confidence-based router — splits elements into export-ready vs needs-review."""
from __future__ import annotations

from dataclasses import dataclass

from core.confidence import ThresholdConfig
from core.descriptor import UnifiedDescriptor
from core.element import MapElement


@dataclass
class RoutedElements:
    """Result of the confidence router."""

    export: list[MapElement]
    review: list[MapElement]


class ConfidenceRouter:
    def __init__(self, thresholds: ThresholdConfig) -> None:
        self.thresholds = thresholds

    def route(self, descriptor: UnifiedDescriptor) -> RoutedElements:
        export: list[MapElement] = []
        review: list[MapElement] = []
        for el in descriptor.elements:
            threshold = self.thresholds.for_type(el.element_type)
            if el.confidence >= threshold:
                export.append(el)
            else:
                review.append(el)
        return RoutedElements(export=export, review=review)


__all__ = ["ConfidenceRouter", "RoutedElements"]
