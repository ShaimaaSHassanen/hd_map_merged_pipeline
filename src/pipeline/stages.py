"""Stage dataclasses for traceability/logging through the runner."""
from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter

from core.descriptor import UnifiedDescriptor
from core.element import MapElement
from data.sample import Sample


@dataclass
class StageTiming:
    name: str
    start: float = field(default_factory=perf_counter)
    end: float | None = None

    def stop(self) -> None:
        self.end = perf_counter()

    @property
    def duration_s(self) -> float:
        return (self.end or perf_counter()) - self.start


@dataclass
class SampleResult:
    sample: Sample
    branch_outputs: dict[str, list[MapElement]] = field(default_factory=dict)
    fused: UnifiedDescriptor | None = None
    export_set: list[MapElement] = field(default_factory=list)
    review_set: list[MapElement] = field(default_factory=list)
    timings: list[StageTiming] = field(default_factory=list)


__all__ = ["SampleResult", "StageTiming"]
