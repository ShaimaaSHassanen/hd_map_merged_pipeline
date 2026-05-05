"""Cross-branch spatial deduplication.

Some elements (e.g. low ground signs at the boundary between ground and aerial domains) can be
detected by both branches. This module owns the merge logic — keep the higher-confidence
detection, drop the duplicate.

Per-element-type deduplication uses simple geometric overlap; richer per-type rules can be added
as the pipeline matures.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

import numpy as np

from core.descriptor import UnifiedDescriptor
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import OrientedBox3D, Point3D, Polygon3D, Polyline3D


def deduplicate_across_branches(descriptor: UnifiedDescriptor, distance_threshold_m: float = 0.5) -> UnifiedDescriptor:
    """Drop elements with the same type that lie within ``distance_threshold_m`` of a higher-confidence peer."""
    by_type: dict[ElementType, list[MapElement]] = defaultdict(list)
    for el in descriptor.elements:
        by_type[el.element_type].append(el)

    kept: list[MapElement] = []
    for type_elements in by_type.values():
        type_elements.sort(key=lambda e: e.confidence, reverse=True)
        accepted: list[MapElement] = []
        for candidate in type_elements:
            if any(_close_enough(candidate, accepted_el, distance_threshold_m) for accepted_el in accepted):
                continue
            accepted.append(candidate)
        kept.extend(accepted)

    return UnifiedDescriptor(elements=kept)


def _close_enough(a: MapElement, b: MapElement, threshold_m: float) -> bool:
    pa = _representative_point(a)
    pb = _representative_point(b)
    if pa is None or pb is None:
        return False
    return float(np.linalg.norm(pa - pb)) < threshold_m


def _representative_point(el: MapElement) -> np.ndarray | None:
    g = el.geometry
    if isinstance(g, Point3D):
        return g.as_array()
    if isinstance(g, OrientedBox3D):
        return g.center.as_array()
    if isinstance(g, (Polyline3D, Polygon3D)):
        return g.points.mean(axis=0)
    return None


__all__ = ["deduplicate_across_branches"]
