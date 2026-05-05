from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from core.element_types import ElementType

if TYPE_CHECKING:
    from core.element import MapElement


@dataclass(frozen=True)
class ConfidenceScore:
    """A normalized confidence score in [0, 1] with the head that produced it.

    Heads typically emit raw logits or sigmoid outputs; the scorer normalizes those into this type
    before the router consumes them. ``raw`` keeps the pre-normalization value for diagnostics.
    """

    value: float
    head: str
    raw: float | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.value <= 1.0:
            raise ValueError(f"ConfidenceScore.value must be in [0, 1]; got {self.value}")


@dataclass
class ThresholdConfig:
    """Per-class confidence thresholds used by the router.

    Lookup precedence (per element):
      1. ``thresholds[attributes.kind]`` — per-class threshold (e.g. ``arrow_left``, ``dashed``)
      2. ``thresholds[element_type.value]`` — per-shape fallback (e.g. ``marking_line``)
      3. ``default``

    The ``thresholds`` dict is keyed by **string**, not by ``ElementType``, so a single dict can
    hold both per-class keys (which aren't ElementType values) and per-shape keys.

    Initial values are placeholders to be tuned after each branch is trained.
    """

    default: float = 0.7
    thresholds: dict[str, float] = field(default_factory=dict)

    def for_element(self, element: MapElement) -> float:
        kind = element.kind
        if kind is not None and str(kind) in self.thresholds:
            return self.thresholds[str(kind)]
        return self.thresholds.get(element.element_type.value, self.default)

    def for_kind(self, kind: str) -> float:
        """Lookup by class name only (no element_type fallback). Used by training-time logic."""
        return self.thresholds.get(kind, self.default)

    @classmethod
    def from_dict(cls, raw: dict) -> ThresholdConfig:
        thresholds: dict[str, float] = {}
        for key, val in (raw.get("thresholds") or {}).items():
            thresholds[str(key)] = float(val)
        return cls(default=float(raw.get("default", 0.7)), thresholds=thresholds)


__all__ = ["ConfidenceScore", "ThresholdConfig"]
