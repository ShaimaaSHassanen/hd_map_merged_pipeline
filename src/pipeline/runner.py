"""Pipeline orchestrator: dataset → branches → top-level heads → fusion → confidence → export.

Reads ``pipeline.yaml`` to decide which dataset, branches, heads, exporters, and thresholds to
use. With branches stubbed (``forward_features`` raises ``NotImplementedError``) the runner
still works end-to-end when ``skip_branch_inference=True`` — it just produces an empty
``UnifiedDescriptor`` and empty exports. This is exactly the behavior the foundation smoke
tests rely on.

PR-3c moved dispatch out of ``Branch.forward`` and into the runner: each branch produces a
feature tensor (``forward_features``) keyed by ``Branch.modality``, and each top-level head
consumes the resulting ``features_per_branch: dict[str, Tensor]`` via its
``forward_inference``. Branches no longer own heads. The dispatcher post-stamps
``SourceInfo.branch`` on emitted elements based on which branch's modality the head's
``attend_to`` resolves to.

A legacy back-compat path is retained for branches that don't expose ``forward_features``
(e.g. simple test stubs that override ``forward`` directly): if the runner is built without
a top-level ``heads`` list, it falls back to per-branch ``forward(sample)``.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from branches.base import resolve_owning_branch
from confidence.router import ConfidenceRouter
from core.confidence import ThresholdConfig
from core.element import MapElement, stamp_source_branch_if_unset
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
    def __init__(
        self,
        dataset: BaseDataset,
        branches: list,
        exporters: list,
        config: RunnerConfig,
        heads: list | None = None,
    ) -> None:
        self.dataset = dataset
        self.branches = branches
        self.heads = list(heads or [])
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

        if self.heads:
            self._dispatch_feature_centric(sample, result)
        else:
            self._dispatch_legacy_per_branch(sample, result)

        timing = StageTiming(name="fusion")
        descriptor = build_unified_descriptor(*result.branch_outputs.values())
        descriptor = deduplicate_across_branches(descriptor, distance_threshold_m=self.config.fusion_distance_m)
        timing.stop()
        result.timings.append(timing)
        result.fused = descriptor

        timing = StageTiming(name="route")
        routed = self.router.route(descriptor)
        timing.stop()
        result.timings.append(timing)
        result.export_set = routed.export
        result.review_set = routed.review
        return result

    def _dispatch_feature_centric(self, sample: Sample, result: SampleResult) -> None:
        """Phase-1 dispatch: per-branch ``forward_features`` → top-level heads' ``forward_inference``.

        Each emitted element gets its ``SourceInfo.branch`` post-stamped to the branch whose
        modality first appears in the head's ``attend_to`` list — single-owner attribution
        even for future multi-modal heads.
        """
        features_per_branch: dict[str, object] = {}
        for branch in self.branches:
            timing = StageTiming(name=f"features:{branch.name}")
            try:
                if self.config.skip_branch_inference:
                    pass
                else:
                    modality = getattr(branch, "modality", "") or branch.name
                    features_per_branch[modality] = branch.forward_features(sample)
            except NotImplementedError:
                log.warning("branch %s.forward_features() not implemented — skipping", branch.name)
            timing.stop()
            result.timings.append(timing)
            result.branch_outputs[branch.name] = []

        for head in self.heads:
            timing = StageTiming(name=f"head:{head.name}")
            owning_branch = resolve_owning_branch(head, self.branches)
            owning_name = owning_branch.name if owning_branch is not None else None
            try:
                if self.config.skip_branch_inference:
                    elements: list[MapElement] = []
                else:
                    raw = list(head.forward_inference(features_per_branch, sample))
                    elements = stamp_source_branch_if_unset(raw, owning_name)
            except (NotImplementedError, KeyError):
                log.warning("head %s.forward_inference() failed — yielding empty list", head.name)
                elements = []
            timing.stop()
            result.timings.append(timing)
            # Bucket head outputs under the owning branch in result.branch_outputs so the dedup
            # / metric-collection downstream (which still keys by branch) keeps working.
            result.branch_outputs.setdefault(owning_name or "_unattached", []).extend(elements)

    def _dispatch_legacy_per_branch(self, sample: Sample, result: SampleResult) -> None:
        """Back-compat dispatch for branches without ``forward_features`` (test stubs etc.)."""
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
    from data.datasets.base import dataset_from_config

    # Trigger registry side-effects (branches and top-level heads).
    import branches  # noqa: F401

    dataset = dataset_from_config(cfg["dataset"])

    branch_instances: list = []
    for branch_cfg in cfg.get("branches", []):
        BranchCls = registry.get_branch(branch_cfg["name"])
        # PR-3c: ``branches[].enabled_heads`` is gone from the schema. Heads live at top
        # level (``cfg["heads"]``). Aerial branch still accepts ``enabled_heads`` for its
        # own legacy heads until Phase 4 migrates them — pass an empty list for Phase-1
        # compatibility.
        try:
            branch_instances.append(BranchCls())
        except TypeError:
            branch_instances.append(BranchCls(enabled_heads=[]))

    head_instances: list = []
    for head_key in cfg.get("heads", []):
        HeadCls = registry.get_head(head_key)
        head_instances.append(HeadCls())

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
    return PipelineRunner(
        dataset=dataset,
        branches=branch_instances,
        exporters=exporters,
        config=runner_cfg,
        heads=head_instances,
    )


__all__ = ["PipelineRunner", "RunnerConfig", "build_runner_from_config"]
