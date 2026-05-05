"""Build a ``UnifiedDescriptor`` from per-branch ``MapElement`` lists."""
from __future__ import annotations

from typing import Iterable

from core.descriptor import UnifiedDescriptor
from core.element import MapElement


def build_unified_descriptor(*branch_outputs: Iterable[MapElement]) -> UnifiedDescriptor:
    """Concatenate the outputs of all branches into a single ``UnifiedDescriptor``.

    Order: ground branch first, then aerial — but consumers downstream are order-agnostic.
    """
    descriptor = UnifiedDescriptor()
    for elements in branch_outputs:
        descriptor.elements.extend(list(elements))
    return descriptor


__all__ = ["build_unified_descriptor"]
