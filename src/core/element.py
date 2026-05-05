from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from core.element_types import ElementType
from core.geometry import Geometry


@dataclass(frozen=True)
class SourceInfo:
    """Provenance for a MapElement: which branch + head produced it, on which sample."""

    branch: str
    head: str
    sample_id: str | None = None
    pose_id: str | None = None
    model_version: str | None = None


@dataclass
class MapElement:
    """The canonical element type that flows through branches → fusion → confidence → export.

    Mirrors the on-disk 3DHD HD_Map/*.json schema. Constructed by io.hd_map (from GT) or by branch
    heads (from inference). Carries both geometry (UTM and/or VRF) and a free-form attribute dict
    so type-specific fields (sign class, marking color, …) round-trip without schema churn.

    The ``descriptor`` is the V_i feature vector from THMA Eq. (1) — used by fusion's NMS and by
    downstream consumers that want an embedding rather than just a class label.
    """

    element_type: ElementType
    geometry: Geometry
    attributes: dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    descriptor: np.ndarray | None = None
    source: SourceInfo | None = None
    element_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence must be in [0, 1]; got {self.confidence}")

    @property
    def kind(self) -> str | None:
        """The class label (sub-type within the element_type umbrella), or None if unset.

        Reads ``attributes.get("kind")``. Used by per-class confidence routing
        (``ThresholdConfig.for_element``), per-class exporter tag emission, and the
        per-class fine-tune flow.
        """
        return (self.attributes or {}).get("kind")

    def with_confidence(self, confidence: float) -> MapElement:
        """Return a copy with a new confidence value (immutable update for routing/fusion)."""
        return MapElement(
            element_type=self.element_type,
            geometry=self.geometry,
            attributes=dict(self.attributes),
            confidence=confidence,
            descriptor=None if self.descriptor is None else self.descriptor.copy(),
            source=self.source,
            element_id=self.element_id,
        )


__all__ = ["MapElement", "SourceInfo"]
