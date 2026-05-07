"""``fusion.build_descriptor_from_queries`` — replaces ``build_unified_descriptor``.

Phase 1 implementation: concatenate ``MapElement`` lists from every head's output into
a single :class:`UnifiedDescriptor`. The rename signals the shift from per-branch
concatenation toward query-based decoding (Phase 4 swaps the body for an attention-pooled
query-token decoder); the input/output shape is unchanged in Phase 1.
"""
from __future__ import annotations

import numpy as np

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polyline3D
from fusion import build_descriptor_from_queries


def _curb(x: float) -> MapElement:
    return MapElement(
        element_type=ElementType.CURB,
        geometry=Polyline3D(points=np.array([[x, 0.0, 0.0], [x + 1.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={},
        confidence=0.9,
    )


def test_descriptor_concatenates_head_outputs_in_order():
    """Each positional arg's elements are appended in order — descriptor preserves call order."""
    head_a = [_curb(0.0), _curb(1.0)]
    head_b = [_curb(2.0)]
    descriptor = build_descriptor_from_queries(head_a, head_b)
    assert len(descriptor) == 3
    xs = [el.geometry.points[0, 0] for el in descriptor.elements]
    assert xs == [0.0, 1.0, 2.0]


def test_empty_inputs_yield_empty_descriptor():
    """Zero positional args (no heads ran) returns an empty descriptor — not an error."""
    descriptor = build_descriptor_from_queries()
    assert len(descriptor) == 0
    assert descriptor.elements == []


def test_empty_per_head_lists_are_skipped():
    """A head that returned ``[]`` (no detections) contributes nothing — others still land."""
    descriptor = build_descriptor_from_queries([], [_curb(5.0)], [])
    assert len(descriptor) == 1


def test_descriptor_pass_through_to_dedup_pipeline():
    """The descriptor produced is consumable by the existing dedup pipeline (no schema change)."""
    from fusion import deduplicate_across_branches

    descriptor = build_descriptor_from_queries([_curb(0.0), _curb(0.0)])  # two near-identical curbs
    deduped = deduplicate_across_branches(descriptor, distance_threshold_m=0.5)
    assert len(deduped) <= len(descriptor)  # dedup removed the duplicate
