# `pipeline/` — runner and stages

End-to-end orchestrator. Reads `pipeline.yaml` to decide:
- Which dataset (`three_dhd` or `production`)
- Which branches (`ground_2_5d`, `aerial_3d`)
- Which top-level heads (`head:<element_type>:<class>` registry keys)
- Which exporters (`lanelet2`, `nds`)
- Per-element-type confidence thresholds

Then iterates the dataset, extracts per-branch features, dispatches them to top-level heads, fuses outputs, routes by confidence, and writes export files + review queue.

## Stages per sample

```
sample → for branch in branches: features_per_branch[branch.modality] = branch.forward_features(sample)
       → for head in heads: head.forward_inference(features_per_branch, sample) → list[MapElement]
       → fusion.build_descriptor_from_queries(*head_outputs) → UnifiedDescriptor
       → fusion.deduplicate_across_branches(descriptor)      → UnifiedDescriptor
       → confidence.ConfidenceRouter.route(descriptor)       → (export_set, review_set)
       → review_queue.append(review_set)
       → if aggregation.enabled: for head in dense_heads: aggregator.add_sample(sample)
                                                              ↓
                                                 (after all samples)
                                                              ↓
       → if aggregation.enabled: aggregated = aggregator.finalize() → routed → all_export
       → for exporter in exporters: exporter.export(all_export_elements, …)
```

Each branch produces a feature tensor keyed by its `Branch.modality` (e.g. `"ground"`) into a single `features_per_branch: dict[str, Tensor]`. Each top-level head (`QueryHead`) consumes that dict via `forward_inference`; its `attend_to: list[str]` declares which modalities it cares about. The runner uses `branches.base.modality_key(branch)` to derive the dict key (with `branch.name` fallback), `resolve_owning_branch(head, branches)` to pick the dispatch owner, and `branches.base.head_can_run(head, features_per_branch)` to decide whether to dispatch each head; emitted elements are post-stamped via `core.element.stamp_source_branch_if_unset` so dedup / metric collection downstream still buckets by branch.

When every enabled head sets `QueryHead.requires_branch_features = False` (e.g. only the [`UnifiedSegHead`](../heads/unified_seg.py) is configured), the runner skips `branch.forward_features(sample)` entirely for that branch — the dominant per-sample cost — and `features_per_branch` arrives empty at every head. Self-contained heads run unconditionally; query-based heads requiring features are skipped via `head_can_run` since their `attend_to` modalities aren't present.

When `heads` is empty (e.g. tests using an `_IdentityBranch`-style stub that overrides `forward(sample)` directly), the runner falls back to a per-branch `branch.forward(sample)` loop — only invoked for stubs that bring their own `forward`, since the ABC has none.

Per-stage timing is captured in `SampleResult.timings` (`features:<branch>` + `head:<head>` per stage in feature-centric mode; `branch:<branch>` in stub fallback).

## Configuration — `configs/pipeline.yaml`

| Key | Default | Meaning |
|---|---|---|
| `dataset.name` | `three_dhd` | Registry name; resolves to `ThreeDHDDataset` / `ProductionDataset` / custom |
| `dataset.root` | — | Path to the dataset root (env-resolvable) |
| `dataset.crs` | `EPSG:32632` | Single CRS for on-disk + working frame (see [data/README.md#configuration](../data/README.md#configuration) for the full dataset param list) |
| `dataset.split` | `test` | (3DHD only) which split JSON to load |
| `branches[].name` | — | Branch registry name (`ground_2_5d` / `aerial_3d`). Heads are top-level under the sibling `heads:` list, not per-branch. |
| `heads` | — | List of top-level head registry keys (`head:<element_type>:<class>`). Each head's `attend_to` declares which branch modalities it consumes. |
| `exporters` | `[lanelet2, nds]` | List of exporter registry names |
| `confidence.default` | `0.7` | Fallback threshold for unlisted element types |
| `confidence.thresholds` | (see [confidence/README.md](../confidence/README.md)) | Per-`ElementType` threshold overrides |
| `fusion.distance_threshold_m` | `0.5` | Spatial dedup radius across branches |
| `out_dir` | `outputs/run_001` | Where exports + review queue land |
| `skip_branch_inference` | `false` | Set `true` to bypass branch inference entirely — useful for smoke runs when branches are stubbed or unavailable. Default keeps branches in the loop. |
| `aggregation.enabled` | `false` | When `true`, splat per-sample dense head masks into a global UTM tile grid; emit one aggregated `MapElement` per real-world feature instead of N parallel per-sample copies. See [aggregation/README.md](../aggregation/README.md). Heads that don't expose `forward_dense` are skipped. |
| `aggregation.tile_size_m` / `aggregation.halo_m` / `aggregation.resolution_m` | `100.0` / `10.0` / `0.05` | UTM grid geometry — tile core size, per-side halo for cross-tile stitching, raster cell size. |
| `aggregation.confidence_threshold` / `aggregation.stitch_distance_m` | `0.5` / `1.0` | Per-cell mask cutoff before extraction; max endpoint distance for cross-tile polyline stitching. |
| `aggregation.morph_close_kernel_px` | `5` | Raster-side morphological closing (dilation → erosion) applied to each per-class binary mask before skeletonization. Bridges sub-kernel-size gaps caused by per-frame prediction noise — two parallel detections within `kernel_px` of each other merge into a single connected component. `0` disables. Default 5 px ≈ 25 cm at 5 cm / px. |
| `aggregation.emit_per_sample` | `false` | Debug knob: when aggregation is on, also keep the per-sample `queue.jsonl` alongside the aggregated output. |
| `aggregation.cleanup.enabled` | `true` | Master switch for the post-stitch cleanup pass (see [aggregation/README.md](../aggregation/README.md) → `cleanup.py`). Set `false` to forward raw stitched output straight to the exporter. |
| `aggregation.cleanup.near_distance_m` / `aggregation.cleanup.min_overlap_fraction` | `0.5` / `0.7` | One-sided coverage-fraction dedup: two same-`kind` polylines are merged when ≥ `min_overlap_fraction` of one polyline's resampled vertices fall within `near_distance_m` of the other. Asymmetric duplicates (short straight polyline + longer curved one) are caught because either side reaching the threshold triggers a merge. |
| `aggregation.cleanup.smooth_factor` | `0.0` | Moving-average smoothing window as a fraction of polyline length; `0.0` disables, `0.1`–`0.3` is a light pass. Endpoints preserved so cross-tile stitching done before this pass remains valid. |
| `aggregation.cleanup.max_segment_angle_deg` | `90.0` | Drop polylines whose maximum inter-segment turn angle exceeds this — scribble guard; a real lane / curb / marking line doesn't bend 90° between adjacent segments. |
| `aggregation.cleanup.max_convex_hull_ratio` | `1.5` | Drop polygons whose `convex_hull_area / polygon_area` exceeds this — degenerate-shape guard catching self-intersecting contours. |

Example:

```yaml
# configs/pipeline.yaml
dataset:
  name: three_dhd
  root: ${oc.env:HD_MAP_DATASET_ROOT}
  split: test
  crs: "EPSG:32632"

branches:
  - name: ground_2_5d
  - name: aerial_3d

heads:
  - head:curb
  - head:marking_line
  - head:marking_polygon
  - head:road_topology
  # Aerial-only heads (traffic_sign / pole / construction) are added here
  # once their QueryHead-based equivalents land in Phase 1.

exporters: [lanelet2, nds]

confidence:
  default: 0.7
  thresholds:
    # per-class (preferred)
    solid: 0.65
    dashed: 0.65
    arrow_left: 0.85
    pedestrian_crossing: 0.7
    # per-shape fallback
    traffic_sign: 0.85
    pole: 0.75

fusion:
  distance_threshold_m: 0.5

out_dir: outputs/run_001
skip_branch_inference: false  # set true to bypass branch inference (smoke runs on stubbed branches)
```

## What's wired today

- Feature-centric dispatch: per-branch `forward_features` → top-level heads' `forward_inference`, with per-stage timing (`features:<branch>` and `head:<head>`).
- Stub fallback: when `heads` is empty, runner falls back to per-branch `branch.forward(sample)` (preserves smoke tests that use `_IdentityBranch`-style stubs that bring their own `forward`).
- Fusion + confidence routing.
- Review-queue append.
- Per-exporter output to `<out_dir>/export/<exporter_name>{.osm | /<bundle>}`.
- Optional multi-frame raster aggregation pass (`aggregation:` config block, `AggregationConfig` dataclass on `RunnerConfig`). When enabled, `PipelineRunner.run()` streams each sample's `forward_dense` outputs into a `RasterAccumulator` then extracts + stitches at end-of-run; per-sample `queue.jsonl` is suppressed unless `emit_per_sample: true`. Implementation contract in [aggregation/README.md](../aggregation/README.md); per-head dense contract in [heads/README.md](../heads/README.md#optional-forward_dense-for-aggregation).
- `build_runner_from_config(cfg, *, ckpt_dir=None, phase=None, from_run=None)` factory that constructs the runner from a parsed YAML dict; reads `branches:` and the top-level `heads:` registry keys. Each branch is built via `training.setup.build_branch_from_name(<registry_name>)`, which resolves the matching `configs/branches/*.yaml` (by inner `name:` field, not file stem) and forwards every architecture kwarg (`backbone_variant`, `bev_crop_size_px`, `backbone_pretrained`, …) to the constructor — so the inference architecture is bit-for-bit identical to whatever `build_trainer` produced from the same YAML. Checkpoint resolution: explicit `ckpt_dir` wins; otherwise `phase` + `from_run` (each falling back to the YAML's `phase` / `from_run` then to `"current"` / `"latest"`) flow through [`training.runs.resolve_resume_checkpoint_dir`](../training/runs.py) to locate `<runs_dir>/<phase>/<run_name>/checkpoints/`. No matching prior run → every component cold-starts.
- `skip_branch_inference: true` short-circuits the per-branch / per-head dispatch so smoke runs with stubbed branches produce empty exports without hitting `NotImplementedError`.

## What's left

The aerial branch's `forward_features` still raises `NotImplementedError` — it gets logged + skipped today; once it lands, sign / pole / construction heads (currently `NotImplementedError` skeletons under `branches/aerial/heads/` until Phase 1 migrates them to `QueryHead`s in `src/heads/`) will register under the top-level `heads:` list and receive `features_per_branch["aerial"]`.

## Visualizing inference outputs

[`scripts/visualize_inference.py`](../../scripts/visualize_inference.py) renders `<run_dir>/review/queue.jsonl` over the dataset's BEV image. Modes: `--sample-id <id>` for a specific sample, `--grid N` for a multi-sample grid, `--no-bev` for a UTM-only scatter when the dataset isn't on the box. Reads the `dataset:` block from `--pipeline-config` (default `configs/pipeline.yaml`) to look up samples by id; writes PNG with `--out`, otherwise calls `plt.show()`.

## Roadmap Tasks

This section tracks task-level work that lands in `pipeline/`. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 1 — Query-based fusion integration

Phase 1 replaces the per-branch `branch.forward(sample) -> list[MapElement]` contract with `branch.forward_features(sample) -> Tensor`, then runs cross-modal `QueryHead`s against those features through the multi-layer transformer decoder in [fusion.decoder_layer](../fusion/decoder_layer.py). The runner drives this new flow. At Phase 1, only ground exists; aerial and camera branches plug in within the same phase without runner-level changes.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Runner stage** — `for branch in branches: branch.forward_features(sample)` keyed by `branch.modality`, then `for head in heads: elements += head.forward_inference(features_per_branch, sample)`. Stub-only per-branch path stays as fallback when no top-level heads are configured. | ✅ | `PipelineRunner._dispatch_feature_centric` runs the new path when `heads` is non-empty; `_dispatch_legacy_per_branch` covers test stubs that bring their own `forward`. `MapElement.source.branch` is post-stamped from `head.attend_to[0]` matched against `Branch.modality`. | `branches/README.md` Phase 1, `fusion/README.md` Phase 1 |
| **`pipeline.yaml > heads` top-level section** — heads live as a top-level list of registry keys (`heads: [head:<element_type>[:<class>], ...]`); each head's `attend_to` is set in code. Branch config keeps backbone params only. | ✅ | `build_runner_from_config` reads `cfg["heads"]` and instantiates each via `registry.get_head`. | `branches/README.md` Phase 1 |
| **`fusion.build_descriptor_from_queries(*head_outputs)` is the descriptor builder** — under query fusion the runner concatenates each head's emitted `MapElement` list directly. Spatial dedup stays as a final guard. | ✅ | `pipeline/runner.py` imports `fusion.build_descriptor_from_queries`; smoke tests pass. | `fusion/README.md` Phase 1 |

### Phase 2 — Corniche pilot — production data ingestion + baseline export

Phase 2 takes the model trained on 3DHD and runs it on the Corniche road end-to-end. Goal: ship a usable Lanelet2 HD map for Corniche with whatever architecture is currently working — no fine-tuning, no architecture refactor (those are Phase 3). Catch domain-gap failures so Phase 3's Qatar-specific labelling effort has a documented baseline to beat.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Production sample drives the runner end-to-end** — `pipeline.yaml > dataset.name: production` works with all wired branches/heads. Camera frames flow through; absent modalities are skipped via `Sample.has_modality`. | ⬜ | `python scripts/run_inference.py --config configs/pipeline_production.yaml` produces non-empty `<out_dir>/export/lanelet2.osm` from at least one Corniche scene | `data/README.md` Phase 2, `loaders/README.md` Phase 2, `branches/camera/README.md` Phase 1 |
| **`configs/pipeline_production.yaml`** — sibling of the 3DHD config with `dataset.name: production`, `dataset.crs: EPSG:32639`, production-tuned confidence thresholds, all branches enabled. | ⬜ | Config loads via `OmegaConf`; runner constructs from it without errors | `data/README.md` Phase 2 |
| **Transfer-eval script** — `scripts/eval_transfer.py` runs inference on a held-out Corniche set with no GT and produces: (1) per-element-type detection counts, (2) confidence histograms, (3) review-queue rate, (4) qualitative export samples for spot-check. No metrics requiring GT. | ⬜ | Script runs on ≥10 Corniche scenes; report written to `outputs/transfer_eval/<timestamp>/report.md` with histograms + 5 sampled `.osm` exports | `confidence/README.md`, `review/README.md` |
| **Failure-mode catalogue** — `docs/baselines/phase_2.md` documents what the 3DHD-trained model gets wrong on Corniche data: per-element-type recall drops (eyeballed against handful of GT-labeled samples), systematic geometry shifts, classes that disappear entirely. This is the input to Phase 3's Qatar-labelling priorities. | ⬜ | Doc exists with at least one observation per element type; informs Phase 3 acceptance criteria | `training/README.md` Phase 3 |

### Phase 5 — Production fine-tuning loop (active-learning operational maturity)

Phase 5 closes the human-review → fine-tune loop on production data, on top of Phase 4's active-learning foundation. The runner gains no new responsibilities — it's the orchestrator that the trainer + review tool call into.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Runner accepts a per-class checkpoint override** — `pipeline.yaml > heads[].class_overrides: {arrow_left: path/to/finetuned.pt}` lets a fine-tuned class swap in without re-running the whole training pipeline. | ⬜ | After fine-tuning `arrow_left` weights, dropping the path into the config swaps them at runner startup; other classes' weights unchanged | `review/README.md` Phase 5, `training/README.md` Phase 3 |
| **End-to-end fine-tune verification** — script that takes a labeled-review batch, runs `HeadFineTuner`, swaps weights via `class_overrides`, re-runs inference on the same scenes, reports before/after recall on the targeted class. | ⬜ | Demonstrated improvement of ≥5pp recall on at least one fine-tuned class on a held-out production set | `review/README.md` Phase 5, `training/README.md` Phase 3 |

### Phase 7 — Change-detection stage

Phase 7 inserts a change-detection stage between confidence routing (high-conf branch) and the exporters. The runner is the orchestrator: it aggregates per-sample predictions into per-tile element lists, calls `change_detection.detect_changes`, and forwards the tagged elements to exporters. See [change_detection/README.md](../change_detection/README.md) for the diff contract.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Per-tile aggregation** — predictions arrive per-`Sample`, but change detection is tile-scoped. Group predictions by tile bbox before calling the diff. | ⬜ | New `runner._group_predictions_by_tile(elements)` returns `dict[tile_id, list[MapElement]]`; integration test on multi-sample tile produces a single change-detection invocation per tile. | `change_detection/README.md` Phase 7 |
| **Runner stage hook** — call `change_detection.detect_changes(per_tile_predictions, cfg)` between high-conf split and `exporter.export(...)`. When `change_detection.existing_map_path` is `null`, the call short-circuits (every element tagged `NEW`). | ⬜ | New `pipeline.yaml > change_detection` block recognised; smoke test with `existing_map_path: null` produces output identical to the pre-change-detection runner; smoke test with a synthetic existing map produces tagged elements. | `change_detection/README.md` Phase 7, `confidence/README.md` |
| **Incremental-export wiring** — when any exporter has `incremental: true`, runner asserts `change_detection.existing_map_path` is non-null, then dispatches to the exporter's incremental path. | ⬜ | Mismatched config raises a clear error at startup; matched config produces a Lanelet2 patch + NDS override JSON in `<out_dir>/export/`. | `export/README.md` Phase 7 |
| **Per-tile output paths** — incremental output is one patch file per tile (full-tile mode keeps the existing single-file-per-exporter convention). | ⬜ | `<out_dir>/export/lanelet2/<tile_id>.patch.osm` written per tile in incremental mode. | `export/README.md` Phase 7 |
| **Removal-candidate routing** — when `change_detection.allow_removals: false` and an element is classified `REMOVED`, runner appends it to the review queue with `kind=removal_candidate` instead of forwarding to the exporter. | ⬜ | Synthetic existing element with no prediction match → review-queue JSONL row with `kind=removal_candidate` and the existing geometry preserved; no delete in the export patch. | `review/README.md`, `change_detection/README.md` Phase 7 |
