from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from core.element import MapElement
from core.element_types import ElementType


@dataclass
class UnifiedDescriptor:
    """Unified element descriptor (THMA Eq. 1: ``D_m = s_0 s_1 ... s_N V_0 V_1 ... V_N``).

    Wraps the list of MapElements emitted by both branches plus the per-element activation vector
    ``s`` and stacked descriptor matrix ``V``. Consumed by fusion's deduplication, confidence
    scoring, and any downstream consumer that wants the THMA-style embedding rather than just
    structured fields.
    """

    elements: list[MapElement] = field(default_factory=list)

    @property
    def activations(self) -> np.ndarray:
        """Per-element activation vector s_i (THMA Eq. 1) — the confidence per element."""
        if not self.elements:
            return np.zeros((0,), dtype=np.float32)
        return np.array([e.confidence for e in self.elements], dtype=np.float32)

    @property
    def descriptor_matrix(self) -> np.ndarray | None:
        """Stacked descriptor matrix V — shape ``(N, D)`` if every element has a descriptor of the
        same dimension; ``None`` otherwise (so downstream code can fall back to structured fields).
        """
        vectors = [e.descriptor for e in self.elements if e.descriptor is not None]
        if not vectors or len(vectors) != len(self.elements):
            return None
        dims = {v.shape for v in vectors}
        if len(dims) != 1:
            return None
        return np.stack(vectors, axis=0)

    def filter_by_type(self, *types: ElementType) -> UnifiedDescriptor:
        """Return a new UnifiedDescriptor containing only elements of the given types."""
        keep = set(types)
        return UnifiedDescriptor(elements=[e for e in self.elements if e.element_type in keep])

    def extend(self, other: UnifiedDescriptor) -> None:
        """In-place concat — used by fusion to combine branch outputs."""
        self.elements.extend(other.elements)

    def __len__(self) -> int:
        return len(self.elements)

    def __iter__(self):
        return iter(self.elements)


__all__ = ["UnifiedDescriptor"]
