from __future__ import annotations

from dataclasses import dataclass, field

from core.element_types import ElementType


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
    """Per-element-type confidence thresholds used by the router.

    Elements with ``confidence >= thresholds[element_type]`` flow to export; otherwise to review.
    Missing entries fall back to ``default``. Initial values are placeholders to be tuned after
    each branch is trained — see configs/pipeline.yaml.
    """

    default: float = 0.7
    thresholds: dict[ElementType, float] = field(default_factory=dict)

    def for_type(self, element_type: ElementType) -> float:
        return self.thresholds.get(element_type, self.default)

    @classmethod
    def from_dict(cls, raw: dict) -> ThresholdConfig:
        thresholds: dict[ElementType, float] = {}
        for key, val in (raw.get("thresholds") or {}).items():
            thresholds[ElementType(key)] = float(val)
        return cls(default=float(raw.get("default", 0.7)), thresholds=thresholds)


__all__ = ["ConfidenceScore", "ThresholdConfig"]
