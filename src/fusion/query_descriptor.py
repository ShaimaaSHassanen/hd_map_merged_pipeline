"""Build a :class:`UnifiedDescriptor` from per-head query outputs.

The runner concatenates each head's ``MapElement`` list into one descriptor after the
feature-centric dispatch — order-preserving, so deduplication / confidence scoring /
exporters see elements in head-iteration order.

The signature ``(*head_outputs: Iterable[MapElement]) -> UnifiedDescriptor`` is the seam
for richer fusion: a future implementation that also pools per-query tokens into the
descriptor matrix ``V`` extends it with an optional ``query_tokens`` keyword without
breaking the current callsite.
"""
from __future__ import annotations

from typing import Iterable

from core.descriptor import UnifiedDescriptor
from core.element import MapElement


def build_descriptor_from_queries(*head_outputs: Iterable[MapElement]) -> UnifiedDescriptor:
    """Concatenate the outputs of all heads into a single :class:`UnifiedDescriptor`.

    Order-preserving — the runner's iteration order over heads determines element order in
    the descriptor; downstream consumers (deduplication, confidence scoring, exporters) are
    order-agnostic.
    """
    descriptor = UnifiedDescriptor()
    for elements in head_outputs:
        descriptor.elements.extend(list(elements))
    return descriptor


__all__ = ["build_descriptor_from_queries"]
