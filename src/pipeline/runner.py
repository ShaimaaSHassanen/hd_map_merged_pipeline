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

from branches.base import head_can_run, head_requires_branch_features, modality_key, resolve_owning_branch
from confidence.router import ConfidenceRouter
from core.confidence import ThresholdConfig
from core.element import MapElement, stamp_source_branch_if_unset
from core.registry import registry
from data.datasets.base import BaseDataset
from data.sample import Sample
from fusion.deduplication import deduplicate_across_branches
from fusion.query_descriptor import build_descriptor_from_queries
from pipeline.stages import SampleResult, StageTiming
from review.queue import ReviewQueue

log = logging.getLogger(__name__)


@dataclass
class AggregationConfig:
    """Multi-frame raster aggregation knobs (see ``src/aggregation/``).

    ``enabled=False`` (default): per-sample MapElements flow straight through to the
    router / exporter / queue, exactly as before. ``enabled=True`` activates the
    accumulator+extractor+stitcher pipeline — per-sample outputs are diverted into a
    global UTM raster, then re-extracted as one MapElement per real-world feature.
    """

    enabled: bool = False
    tile_size_m: float = 100.0
    halo_m: float = 10.0
    resolution_m: float = 0.05  # match BEV input resolution; no precision loss
    confidence_threshold: float = 0.5
    stitch_distance_m: float = 1.0
    morph_close_kernel_px: int = 5  # bridge sub-25cm gaps between parallel detections of the same element
    emit_per_sample: bool = False  # debug knob: keep per-sample queue.jsonl alongside aggregated output

    # Cleanup pass (geometric priors applied after stitching).
    cleanup_enabled: bool = True
    cleanup_near_distance_m: float = 0.5             # "near" threshold for one-sided coverage dedup
    cleanup_min_overlap_fraction: float = 0.7        # ≥ this fraction of one polyline near the other → duplicate
    cleanup_smooth_factor: float = 0.0               # 0 = no smoothing; 0.1-0.3 = light moving-avg
    cleanup_max_segment_angle_deg: float = 90.0      # drop polylines that turn > this between segments
    cleanup_max_convex_hull_ratio: float = 1.5       # drop polygons with hull/poly area > this


@dataclass
class RunnerConfig:
    dataset_name: str
    branch_names: list[str]
    exporter_names: list[str]
    thresholds: ThresholdConfig
    out_dir: Path
    fusion_distance_m: float = 0.5
    skip_branch_inference: bool = False  # if True, branches are not invoked — useful for tests
    aggregation: AggregationConfig = None  # type: ignore[assignment]  populated in __post_init__

    def __post_init__(self) -> None:
        if self.aggregation is None:
            self.aggregation = AggregationConfig()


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
        aggregator = self._build_aggregator() if self.config.aggregation.enabled else None
        emit_per_sample = aggregator is None or self.config.aggregation.emit_per_sample

        n = len(self.dataset) if hasattr(self.dataset, "__len__") else None
        for i, sample in enumerate(self._iter_samples()):
            if max_samples is not None and i >= max_samples:
                break
            result = self._run_one(sample)
            results.append(result)
            if aggregator is not None:
                aggregator.add_sample(sample)
            if emit_per_sample:
                all_export.extend(result.export_set)
                self.review_queue.append(result.review_set)
            if i % 50 == 0 and n:
                log.info("processed %d/%d samples", i + 1, n)

        if aggregator is not None:
            aggregated = aggregator.finalize()
            log.info("aggregation produced %d MapElements after stitching", len(aggregated))
            routed = self._route_elements(aggregated)
            all_export.extend(routed.export)
            self.review_queue.append(routed.review)

        self._run_exporters(all_export)
        return results

    def _build_aggregator(self):
        """Construct a streaming aggregator over all dataset poses + the dense-mask heads.

        Runs lazily — defers the import of ``aggregation`` so projects that don't enable
        aggregation don't pay the cv2/scipy import cost. Returns ``None`` when no head
        exposes ``forward_dense`` (the aggregator has nothing to consume).
        """
        from aggregation import RasterAccumulator, TileGrid

        dense_heads = [h for h in self.heads if hasattr(h, "forward_dense")]
        if not dense_heads:
            log.warning("aggregation.enabled=true but no head exposes forward_dense — skipping")
            return None
        # Compute the global UTM extent over every sample's pose with a half-BEV margin
        # so the grid covers each sample's full footprint. Streamed first-pass through the
        # dataset's pose list (cheap; doesn't load BEV images).
        x_min, y_min, x_max, y_max = self._compute_dataset_utm_extent()
        cfg = self.config.aggregation
        grid = TileGrid.from_utm_extent(
            x_min, y_min, x_max, y_max,
            tile_size_m=cfg.tile_size_m,
            halo_m=cfg.halo_m,
            resolution_m=cfg.resolution_m,
        )
        log.info(
            "aggregation grid: %d × %d tiles (%.1f × %.1f m each, %d cells/tile)",
            grid.nx, grid.ny, grid.tile_size_m, grid.tile_size_m, grid.processing_size_px() ** 2,
        )
        # Union the head's class lists (typically just one head's classes).
        all_classes: list[str] = []
        seen: set[str] = set()
        for head in dense_heads:
            for cls in getattr(head, "classes", []):
                if cls not in seen:
                    all_classes.append(cls)
                    seen.add(cls)
        accumulator = RasterAccumulator(grid, all_classes)
        return _AggregationDriver(self, accumulator, dense_heads, all_classes)

    def _compute_dataset_utm_extent(self) -> tuple[float, float, float, float]:
        """First-pass over the dataset's poses to determine the global UTM bounding box.

        Reads ``Sample.sample_pose`` only — does NOT load BEV images or point clouds, so
        even on a 13k-sample dataset the pass is sub-second. The bounding box is padded
        by one BEV half-extent so each sample's footprint fits inside the grid.
        """
        from loaders.bev_image import BEV_HALF_EXTENT_M
        x_min = y_min = float("inf")
        x_max = y_max = float("-inf")
        poses = getattr(self.dataset, "_poses", None)
        if poses is not None:
            for p in poses:
                x_min = min(x_min, p.x_utm)
                y_min = min(y_min, p.y_utm)
                x_max = max(x_max, p.x_utm)
                y_max = max(y_max, p.y_utm)
        else:
            for s in self._iter_samples():
                p = s.sample_pose
                x_min = min(x_min, p.x_utm)
                y_min = min(y_min, p.y_utm)
                x_max = max(x_max, p.x_utm)
                y_max = max(y_max, p.y_utm)
        margin = BEV_HALF_EXTENT_M * 1.5  # 1.5× to safely include rotated BEV corners
        return x_min - margin, y_min - margin, x_max + margin, y_max + margin

    def _route_elements(self, elements: list[MapElement]):
        """Route a flat ``list[MapElement]`` through the confidence threshold (export vs review)."""
        from core.descriptor import UnifiedDescriptor
        return self.router.route(UnifiedDescriptor(elements=elements))

    def _features_for_dense_heads(self, sample: Sample) -> dict[str, object]:
        """Recompute branch features for any dense head that needs them.

        The unified-seg head (the only built-in dense head) doesn't read branch
        features (``requires_branch_features=False``), so this short-circuits to an
        empty dict for the segmentation-fallback configuration. Future dense heads
        that DO need features pay one branch forward per sample at aggregation time.
        """
        features_per_branch: dict[str, object] = {}
        any_dense_head_needs_features = any(
            getattr(h, "forward_dense", None) is not None and head_requires_branch_features(h)
            for h in self.heads
        )
        if not any_dense_head_needs_features:
            return features_per_branch
        for branch in self.branches:
            if not all(sample.has_field(f) for f in branch.requires):
                continue
            try:
                features_per_branch[modality_key(branch)] = branch.forward_features(sample)
            except NotImplementedError:
                pass
        return features_per_branch

    def _run_one(self, sample: Sample) -> SampleResult:
        result = SampleResult(sample=sample)

        if self.heads:
            self._dispatch_feature_centric(sample, result)
        else:
            self._dispatch_legacy_per_branch(sample, result)

        timing = StageTiming(name="fusion")
        descriptor = build_descriptor_from_queries(*result.branch_outputs.values())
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
        """Per-branch ``forward_features`` → top-level heads' ``forward_inference``.

        Branches whose ``requires`` fields aren't all populated by the sample are skipped.
        Heads whose ``attend_to`` modalities have zero overlap with the available
        ``features_per_branch`` are skipped. The remaining heads attend to whichever subset
        of their declared modalities is actually present — graceful degradation rather than
        all-or-nothing.

        Each emitted element gets its ``SourceInfo.branch`` post-stamped to the branch whose
        modality first appears in the head's ``attend_to`` list — single-owner attribution
        even for multi-modal heads.
        """
        features_per_branch: dict[str, object] = {}
        any_head_needs_features = any(head_requires_branch_features(h) for h in self.heads)
        for branch in self.branches:
            timing = StageTiming(name=f"features:{branch.name}")
            if self.config.skip_branch_inference:
                pass
            elif not any_head_needs_features:
                log.debug(
                    "branch %s skipped — no enabled head requires branch features",
                    branch.name,
                )
            elif not all(sample.has_field(f) for f in branch.requires):
                log.debug(
                    "branch %s skipped — sample lacks required fields %s",
                    branch.name, branch.requires,
                )
            else:
                try:
                    features_per_branch[modality_key(branch)] = branch.forward_features(sample)
                except NotImplementedError:
                    log.warning("branch %s.forward_features() not implemented — skipping", branch.name)
            timing.stop()
            result.timings.append(timing)
            result.branch_outputs[branch.name] = []

        for head in self.heads:
            timing = StageTiming(name=f"head:{head.name}")
            owning_branch = resolve_owning_branch(head, self.branches)
            owning_name = owning_branch.name if owning_branch is not None else None
            skip_head = self.config.skip_branch_inference or not head_can_run(head, features_per_branch)
            if skip_head:
                elements: list[MapElement] = []
                if not self.config.skip_branch_inference:
                    log.debug(
                        "head %s skipped — none of attend_to=%s in features_per_branch=%s",
                        head.name, head.attend_to, sorted(features_per_branch),
                    )
            else:
                raw = list(head.forward_inference(features_per_branch, sample))
                elements = stamp_source_branch_if_unset(raw, owning_name)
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


def _load_inference_checkpoints(
    branches_list: list,
    heads_list: list,
    ckpt_dir: Path,
) -> None:
    """Cold-start-friendly checkpoint loading for the inference runner.

    Walks the same per-component shape the trainer uses (``branch.named_components()`` for
    backbones + per-head ``named_subcomponents()`` for per-class classifier subs + flat
    layout for everything else). Missing ``.pt`` files log a one-line cold-start notice and
    leave the module at its constructor-default state — exactly the active-learning seam
    where you ship a single class's ``.pt`` and the rest stay fresh-init.
    """
    from training.checkpoints import load_component

    def _try_load(module, *, category: str, name: str) -> None:
        ok = load_component(module, ckpt_dir, category=category, name=name)
        if ok:
            log.info("loaded %s/%s.pt", category, name)
        else:
            log.warning("%s/%s.pt missing — cold-starting from module init", category, name)

    for branch in branches_list:
        for category, name, module in branch.named_components():
            _try_load(module, category=category, name=name)

    for head in heads_list:
        head_name = getattr(head, "name", type(head).__name__)
        subs = list(getattr(head, "named_subcomponents", lambda: iter(()))())
        if subs:
            for sub_name, sub_module in subs:
                _try_load(sub_module, category="heads", name=f"{head_name}/{sub_name}")
        else:
            _try_load(head, category="heads", name=head_name)


def build_runner_from_config(
    cfg: dict,
    *,
    ckpt_dir: Path | None = None,
    phase: str | None = None,
    from_run: str | None = None,
) -> PipelineRunner:
    """Construct a runner from a parsed YAML config dict — used by `scripts/run_inference.py`.

    Checkpoint resolution order (first match wins):

    1. ``ckpt_dir`` (explicit path, e.g. ``--checkpoint-dir`` on the CLI) — loads directly.
    2. ``phase`` + ``from_run`` (or YAML's ``runs_dir`` + ``phase`` + ``from_run``) —
       resolves ``<runs_dir>/<phase>/<run_name>/checkpoints/`` via :mod:`training.runs`.
       ``from_run`` defaults to "latest" (most-recent run with ``.pt`` files in the phase).
    3. No checkpoints → cold-start every component.

    The same per-component layout is used everywhere: ``<ckpt_root>/<category>/<name>.pt``
    + per-class subcomponents under ``<ckpt_root>/heads/<head_name>/<class>.pt``.
    """
    from data.datasets.base import dataset_from_config

    # Trigger registry side-effects (branches and top-level heads).
    import branches  # noqa: F401

    dataset = dataset_from_config(cfg["dataset"])

    # Construct branches via the shared builder so the inference architecture matches the
    # one ``build_trainer`` produced — same ``configs/branches/<name>.yaml``, same kwargs.
    # Calling ``BranchCls()`` directly here (the previous shape) silently fell back to the
    # class's default ``backbone_variant`` and broke checkpoint loading whenever the branch
    # yaml overrode the default (e.g. ``MiT-B0`` checkpoints into a default ``MiT-B2`` model).
    from training.setup import build_branch_from_name

    branch_instances: list = []
    for branch_cfg in cfg.get("branches", []):
        branch_instances.append(build_branch_from_name(branch_cfg["name"]))

    head_instances: list = []
    enabled_head_keys = list(cfg.get("heads", []))
    if enabled_head_keys:
        import decoders  # noqa: F401  (registry side-effects)
        from training.setup import build_heads_with_shared_decoders

        # Pick the first branch with a ``backbone`` attribute as the reference for the
        # head's ``in_channels``. Phase-1 heads have ``attend_to=["ground"]`` so they
        # consume the ground branch's backbone output. Phase-3 multi-modal heads will
        # need per-modality projections (the head's ``modality_proj`` already handles
        # that — different ``in_channels`` per modality).
        in_channels = 256
        for branch in branch_instances:
            backbone = getattr(branch, "backbone", None)
            if backbone is not None and hasattr(backbone, "out_channels"):
                in_channels = backbone.out_channels
                break

        heads_by_registry_key, _decoder_modules, _head_cfgs = build_heads_with_shared_decoders(
            enabled_head_keys, in_channels=in_channels
        )
        head_instances = list(heads_by_registry_key.values())

    # Resolve checkpoint directory by precedence: explicit ckpt_dir → runs/<phase>/<run>/checkpoints
    # → no checkpoints (cold-start).
    from training.runs import resolve_resume_checkpoint_dir

    resolved_ckpt_dir: Path | None = ckpt_dir
    if resolved_ckpt_dir is None:
        resolved_ckpt_dir = resolve_resume_checkpoint_dir(
            Path(cfg.get("runs_dir", "runs")),
            phase or cfg.get("phase") or "current",
            from_run or cfg.get("from_run") or "latest",
        )

    if resolved_ckpt_dir is not None and resolved_ckpt_dir.exists():
        log.info("inference loading checkpoints from %s", resolved_ckpt_dir)
        _load_inference_checkpoints(branch_instances, head_instances, resolved_ckpt_dir)
    else:
        log.warning("no checkpoint directory resolved — every component cold-starts")

    exporters = [registry.get_exporter(name)() for name in cfg.get("exporters", [])]

    agg_cfg_dict = cfg.get("aggregation", {}) or {}
    cleanup_cfg = (agg_cfg_dict.get("cleanup", {}) or {})
    aggregation_cfg = AggregationConfig(
        enabled=bool(agg_cfg_dict.get("enabled", False)),
        tile_size_m=float(agg_cfg_dict.get("tile_size_m", 100.0)),
        halo_m=float(agg_cfg_dict.get("halo_m", 10.0)),
        resolution_m=float(agg_cfg_dict.get("resolution_m", 0.05)),
        confidence_threshold=float(agg_cfg_dict.get("confidence_threshold", 0.5)),
        stitch_distance_m=float(agg_cfg_dict.get("stitch_distance_m", 1.0)),
        morph_close_kernel_px=int(agg_cfg_dict.get("morph_close_kernel_px", 5)),
        emit_per_sample=bool(agg_cfg_dict.get("emit_per_sample", False)),
        cleanup_enabled=bool(cleanup_cfg.get("enabled", True)),
        cleanup_near_distance_m=float(cleanup_cfg.get("near_distance_m", 0.5)),
        cleanup_min_overlap_fraction=float(cleanup_cfg.get("min_overlap_fraction", 0.7)),
        cleanup_smooth_factor=float(cleanup_cfg.get("smooth_factor", 0.0)),
        cleanup_max_segment_angle_deg=float(cleanup_cfg.get("max_segment_angle_deg", 90.0)),
        cleanup_max_convex_hull_ratio=float(cleanup_cfg.get("max_convex_hull_ratio", 1.5)),
    )
    runner_cfg = RunnerConfig(
        dataset_name=cfg["dataset"]["name"],
        branch_names=[b["name"] for b in cfg.get("branches", [])],
        exporter_names=list(cfg.get("exporters", [])),
        thresholds=ThresholdConfig.from_dict(cfg.get("confidence", {})),
        out_dir=Path(cfg.get("out_dir", "outputs/run")),
        fusion_distance_m=float(cfg.get("fusion", {}).get("distance_threshold_m", 0.5)),
        skip_branch_inference=bool(cfg.get("skip_branch_inference", False)),
        aggregation=aggregation_cfg,
    )

    # Snapshot the inference run's config + which checkpoint dir was loaded into the
    # output dir (parallel to training's manifest, but rooted at out_dir not run_dir
    # — inference doesn't write to runs/).
    from training.runs import write_run_manifest
    runner_cfg.out_dir.mkdir(parents=True, exist_ok=True)
    write_run_manifest(
        runner_cfg.out_dir,
        configs={"pipeline": cfg},
        extra={
            "loaded_checkpoint_dir": str(resolved_ckpt_dir) if resolved_ckpt_dir else None,
            "out_dir": str(runner_cfg.out_dir),
        },
    )

    return PipelineRunner(
        dataset=dataset,
        branches=branch_instances,
        exporters=exporters,
        config=runner_cfg,
        heads=head_instances,
    )


class _AggregationDriver:
    """Streaming aggregation orchestrator — wraps the accumulator and finalisation flow.

    Lives inside the runner module rather than in ``aggregation/`` because it bridges
    the runner-private state (heads, dataset) with the pure aggregation primitives.
    """

    def __init__(self, runner: "PipelineRunner", accumulator, dense_heads, classes: list[str]) -> None:
        self.runner = runner
        self.accumulator = accumulator
        self.dense_heads = dense_heads
        self.classes = classes

    def add_sample(self, sample: Sample) -> None:
        """Run each dense head's ``forward_dense`` on ``sample`` and splat into the accumulator.

        Each dense head returns ``dict[class_name, (H, W) float]``; the accumulator merges
        per-class. Heads with no class overlap with the accumulator's class list contribute
        nothing (silently filtered).
        """
        features_per_branch = self.runner._features_for_dense_heads(sample)
        for head in self.dense_heads:
            try:
                masks = head.forward_dense(features_per_branch, sample)
            except Exception:  # noqa: BLE001  aggregation must never crash the run
                log.exception("forward_dense failed on head %s — skipping this sample", head.name)
                continue
            self.accumulator.add_sample(sample, masks)

    def finalize(self) -> list[MapElement]:
        """After all samples added, extract → stitch → cleanup. Returns aggregated MapElements."""
        from aggregation import (
            extract_polylines_from_tile,
            filter_by_curvature,
            filter_by_length,
            filter_polygons_by_shape,
            merge_overlapping_polylines,
            smooth_polylines,
            stitch_across_tile_boundaries,
        )

        cfg = self.runner.config.aggregation
        per_tile_elements: list[MapElement] = []
        for tile_idx, raster in self.accumulator.tiles_with_data():
            per_tile_elements.extend(extract_polylines_from_tile(
                self.accumulator.grid, tile_idx, raster, self.classes,
                confidence_threshold=cfg.confidence_threshold,
                morph_close_kernel_px=cfg.morph_close_kernel_px,
            ))
        log.info(
            "aggregation: extracted %d MapElements from %d tiles before stitching",
            len(per_tile_elements), self.accumulator.num_tiles_covered(),
        )
        stitched = stitch_across_tile_boundaries(
            per_tile_elements, stitch_distance_m=cfg.stitch_distance_m,
        )
        if not cfg.cleanup_enabled:
            return stitched
        n_before = len(stitched)
        cleaned = merge_overlapping_polylines(
            stitched,
            near_distance_m=cfg.cleanup_near_distance_m,
            min_overlap_fraction=cfg.cleanup_min_overlap_fraction,
        )
        cleaned = filter_by_length(cleaned)
        cleaned = filter_by_curvature(cleaned, max_segment_angle_deg=cfg.cleanup_max_segment_angle_deg)
        cleaned = filter_polygons_by_shape(cleaned, max_convex_hull_ratio=cfg.cleanup_max_convex_hull_ratio)
        if cfg.cleanup_smooth_factor > 0:
            cleaned = smooth_polylines(cleaned, smoothing_factor=cfg.cleanup_smooth_factor)
        log.info(
            "aggregation cleanup: %d MapElements before → %d after (dropped %d via dedup/length/curvature/shape filters)",
            n_before, len(cleaned), n_before - len(cleaned),
        )
        return cleaned


__all__ = ["AggregationConfig", "PipelineRunner", "RunnerConfig", "build_runner_from_config"]
