"""Pipeline orchestrator: dataset → branches → fusion → confidence → export + review queue.

Reads ``pipeline.yaml`` to decide which dataset, branches, exporters, and thresholds to use.
With branches stubbed (`forward` raises `NotImplementedError`) the runner still works end-to-end
when a branch's inference is *not* enabled — it just produces an empty `UnifiedDescriptor` and
empty exports. This is exactly the behavior the smoke tests rely on.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from confidence.router import ConfidenceRouter
from core.confidence import ThresholdConfig
from core.element import MapElement
from core.registry import registry
from data.datasets.base import BaseDataset
from data.sample import Sample
from fusion.deduplication import deduplicate_across_branches
from fusion.descriptor_fusion import build_unified_descriptor
from pipeline.stages import SampleResult, StageTiming
from review.queue import ReviewQueue

log = logging.getLogger(__name__)


@dataclass
class RunnerConfig:
    dataset_name: str
    branch_names: list[str]
    exporter_names: list[str]
    thresholds: ThresholdConfig
    out_dir: Path
    fusion_distance_m: float = 0.5
    skip_branch_inference: bool = False  # if True, branches are not invoked — useful for tests


class PipelineRunner:
    def __init__(self, dataset: BaseDataset, branches: list, exporters: list, config: RunnerConfig) -> None:
        self.dataset = dataset
        self.branches = branches
        self.exporters = exporters
        self.config = config
        self.router = ConfidenceRouter(config.thresholds)
        self.review_queue = ReviewQueue(config.out_dir / "review" / "queue.jsonl")

    def run(self, max_samples: int | None = None) -> list[SampleResult]:
        results: list[SampleResult] = []
        all_export: list[MapElement] = []

        n = len(self.dataset) if hasattr(self.dataset, "__len__") else None
        for i, sample in enumerate(self._iter_samples()):
            if max_samples is not None and i >= max_samples:
                break
            result = self._run_one(sample)
            results.append(result)
            all_export.extend(result.export_set)
            self.review_queue.append(result.review_set)
            if i % 50 == 0 and n:
                log.info("processed %d/%d samples", i + 1, n)

        self._run_exporters(all_export)
        return results

    def _run_one(self, sample: Sample) -> SampleResult:
        result = SampleResult(sample=sample)

        # Branch inference (skipped if branches stubbed and config.skip_branch_inference=True)
        for branch in self.branches:
            timing = StageTiming(name=f"branch:{branch.name}")
            try:
                if self.config.skip_branch_inference:
                    elements: list[MapElement] = []
                else:
                    elements = list(branch.forward(sample))
            except NotImplementedError:
                log.warning("branch %s.forward() not implemented — yielding empty list", branch.name)
                elements = []
            timing.stop()
            result.timings.append(timing)
            result.branch_outputs[branch.name] = elements

        # Fusion
        timing = StageTiming(name="fusion")
        descriptor = build_unified_descriptor(*result.branch_outputs.values())
        descriptor = deduplicate_across_branches(descriptor, distance_threshold_m=self.config.fusion_distance_m)
        timing.stop()
        result.timings.append(timing)
        result.fused = descriptor

        # Confidence routing
        timing = StageTiming(name="route")
        routed = self.router.route(descriptor)
        timing.stop()
        result.timings.append(timing)
        result.export_set = routed.export
        result.review_set = routed.review
        return result

    def _iter_samples(self) -> Iterable[Sample]:
        if hasattr(self.dataset, "__iter__"):
            yield from self.dataset
        else:
            for i in range(len(self.dataset)):
                yield self.dataset[i]

    def _run_exporters(self, elements: list[MapElement]) -> dict[str, Path]:
        out: dict[str, Path] = {}
        export_dir = self.config.out_dir / "export"
        export_dir.mkdir(parents=True, exist_ok=True)
        for exporter in self.exporters:
            target = export_dir / exporter.name
            written = exporter.export(elements, target)
            log.info("wrote %s exporter output to %s", exporter.name, written)
            out[exporter.name] = written
        return out


def build_runner_from_config(cfg: dict) -> PipelineRunner:
    """Construct a runner from a parsed YAML config dict — used by `scripts/run_inference.py`."""
    DatasetCls = registry.get_dataset(cfg["dataset"]["name"])
    dataset = DatasetCls(_dataset_config_from(cfg["dataset"]))

    branches = []
    for branch_cfg in cfg.get("branches", []):
        BranchCls = registry.get_branch(branch_cfg["name"])
        branches.append(BranchCls(enabled_heads=branch_cfg.get("enabled_heads", [])))

    exporters = [registry.get_exporter(name)() for name in cfg.get("exporters", [])]

    runner_cfg = RunnerConfig(
        dataset_name=cfg["dataset"]["name"],
        branch_names=[b["name"] for b in cfg.get("branches", [])],
        exporter_names=list(cfg.get("exporters", [])),
        thresholds=ThresholdConfig.from_dict(cfg.get("confidence", {})),
        out_dir=Path(cfg.get("out_dir", "outputs/run")),
        fusion_distance_m=float(cfg.get("fusion", {}).get("distance_threshold_m", 0.5)),
        skip_branch_inference=bool(cfg.get("skip_branch_inference", False)),
    )
    return PipelineRunner(dataset=dataset, branches=branches, exporters=exporters, config=runner_cfg)


def _dataset_config_from(cfg: dict):
    """Map a dataset YAML block to the right dataset config dataclass."""
    name = cfg["name"]
    DatasetCls = registry.get_dataset(name)
    # Each dataset class declares its config dataclass via __init__ signature; here we trust the
    # caller to have aligned the YAML with the dataclass fields.
    import inspect
    config_param = inspect.signature(DatasetCls.__init__).parameters.get("config")
    if config_param is None:
        raise TypeError(f"Dataset {name} __init__ has no 'config' parameter")
    ConfigCls = config_param.annotation
    fields = {k: v for k, v in cfg.items() if k != "name"}
    fields["root"] = Path(fields["root"])
    return ConfigCls(**fields)


__all__ = ["PipelineRunner", "RunnerConfig", "build_runner_from_config"]
