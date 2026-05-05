# `pipeline/` — runner and stages

End-to-end orchestrator. Reads `pipeline.yaml` to decide:
- Which dataset (`three_dhd` or `production`)
- Which branches (`ground_2_5d`, `aerial_3d`)
- Which heads per branch
- Which exporters (`lanelet2`, `nds`)
- Per-element-type confidence thresholds

Then iterates the dataset, runs each branch, fuses outputs, routes by confidence, and writes export files + review queue.

## Stages per sample

```
sample → for branch in branches: branch.forward(sample) → list[MapElement]
       → fusion.build_unified_descriptor(*branch_outputs) → UnifiedDescriptor
       → fusion.deduplicate_across_branches(descriptor)   → UnifiedDescriptor
       → confidence.ConfidenceRouter.route(descriptor)    → (export_set, review_set)
       → review_queue.append(review_set)
                                                            ↓
                                               (after all samples)
                                                            ↓
       → for exporter in exporters: exporter.export(all_export_elements, …)
```

Per-stage timing is captured in `SampleResult.timings`.

## Configuration — `configs/pipeline.yaml`

| Key | Default | Meaning |
|---|---|---|
| `dataset.name` | `three_dhd` | Registry name; resolves to `ThreeDHDDataset` / `ProductionDataset` / custom |
| `dataset.root` | — | Path to the dataset root (env-resolvable) |
| `dataset.crs` | `EPSG:32632` | Single CRS for on-disk + working frame (see [data/README.md#configuration](../data/README.md#configuration) for the full dataset param list) |
| `dataset.split` | `test` | (3DHD only) which split JSON to load |
| `branches[].name` | — | Branch registry name (`ground_2_5d` / `aerial_3d`) |
| `branches[].enabled_heads` | — | List of head short-names (without `<branch>:` prefix) |
| `exporters` | `[lanelet2, nds]` | List of exporter registry names |
| `confidence.default` | `0.7` | Fallback threshold for unlisted element types |
| `confidence.thresholds` | (see [confidence/README.md](../confidence/README.md)) | Per-`ElementType` threshold overrides |
| `fusion.distance_threshold_m` | `0.5` | Spatial dedup radius across branches |
| `out_dir` | `outputs/run_001` | Where exports + review queue land |
| `skip_branch_inference` | `false` | If `true`, branches aren't invoked — used by the foundation smoke test before model code lands |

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
    enabled_heads:
      - curbs
      - marking_line_detector
      - marking_line_classifier
      - marking_polygon_detector
      - marking_polygon_classifier
  - name: aerial_3d
    enabled_heads: [traffic_sign, pole, construction]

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
skip_branch_inference: true   # flip to false once branches are implemented
```

## What's wired today

- Dataset → branch loop with per-stage timing.
- Fusion + confidence routing.
- Review-queue append.
- Per-exporter output to `<out_dir>/export/<exporter_name>{.osm | /<bundle>}`.
- `build_runner_from_config(cfg)` factory that constructs the runner from a parsed YAML dict.
- `skip_branch_inference: true` lets the foundation smoke test produce empty exports without hitting `NotImplementedError`.

## What's left

When the branches' `forward` lands, the runner needs no changes — it already calls `branch.forward(sample)` and gracefully handles `NotImplementedError`. The first real run just stops returning empty lists.

## Roadmap Tasks

This section tracks task-level work that lands in `pipeline/`. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 3 — Query-based fusion integration

Phase 3 replaces the per-branch `branch.forward(sample) -> list[MapElement]` contract with `branch.forward_features(sample) -> Tensor`, then runs cross-modal `QueryHead`s against those features through `fusion.cross_attention`. The runner drives this new flow. At Phase 3, only ground exists; aerial and camera branches plug in under Phase 4 without runner-level changes.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Runner stage rewrite** — replace the `for branch in branches: branch.forward(sample)` loop with: (1) `features = {b.name: b.forward_features(sample) for b in branches if sample.has_modality(b.name)}`, (2) `for head in heads: elements += head.run(features, sample)`. The legacy path stays gated on `cfg.use_query_fusion: false` until Phase 3 lands. | ⬜ | New `runner.run_query_fusion_sample(sample)` exists alongside the legacy path; toggling `use_query_fusion` in `pipeline.yaml` selects between them; both produce parseable Lanelet2 output | `branches/README.md` Phase 3, `fusion/README.md` Phase 3 |
| **`pipeline.yaml > heads` top-level section** — heads no longer live under `branches[].enabled_heads`. New schema: `heads: [{name: lane_marking, attend_to: [ground, camera]}, ...]`. Branch config keeps backbone params only. | ⬜ | YAML schema documented in this README; `build_runner_from_config` accepts both schemas during transition (deprecation warning on the legacy form) | `branches/README.md` Phase 3 |
| **Drop `descriptor_fusion.build_unified_descriptor` call** — under query fusion the branch outputs are already a single list. Replace with `fusion.build_descriptor_from_queries(query_outputs)`. Legacy dedup stays as a final guard. | ⬜ | Runner imports the new function; smoke test produces same exports modulo confidence-tie ordering | `fusion/README.md` Phase 3 |

### Phase 6 — Production data ingestion + transfer eval

Phase 6 takes the model trained on 3DHD and runs it on production data without re-training. Goal: catch domain-gap failures before fine-tuning starts, so Phase 7 has a documented baseline to beat.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Production sample drives the runner end-to-end** — `pipeline.yaml > dataset.name: production` works with all wired branches/heads. Camera frames flow through; absent modalities are skipped via `Sample.has_modality`. | ⬜ | `python scripts/run_inference.py --config configs/pipeline_production.yaml` produces non-empty `<out_dir>/export/lanelet2.osm` from at least one production scene | `data/README.md` Phase 6, `loaders/README.md` Phase 6, `branches/camera/README.md` Phase 4 |
| **`configs/pipeline_production.yaml`** — sibling of the 3DHD config with `dataset.name: production`, `dataset.crs: EPSG:32639`, production-tuned confidence thresholds, all branches enabled. | ⬜ | Config loads via `OmegaConf`; runner constructs from it without errors | `data/README.md` Phase 6 |
| **Transfer-eval script** — `scripts/eval_transfer.py` runs inference on a held-out production set with no GT and produces: (1) per-element-type detection counts, (2) confidence histograms, (3) review-queue rate, (4) qualitative export samples for spot-check. No metrics requiring GT. | ⬜ | Script runs on ≥10 production scenes; report written to `outputs/transfer_eval/<timestamp>/report.md` with histograms + 5 sampled `.osm` exports | `confidence/README.md`, `review/README.md` |
| **Failure-mode catalogue** — `docs/baselines/phase_6.md` documents what the 3DHD-trained model gets wrong on production data: per-element-type recall drops (eyeballed against handful of GT-labeled samples), systematic geometry shifts, classes that disappear entirely. This is the input to Phase 7's fine-tuning priorities. | ⬜ | Doc exists with at least one observation per element type; informs Phase 7 acceptance criteria | `training/README.md` Phase 7 |

### Phase 7 — Production fine-tuning loop

Phase 7 closes the human-review → fine-tune loop on production data. The runner gains no new responsibilities — it's the orchestrator that the trainer + review tool call into.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Runner accepts a per-class checkpoint override** — `pipeline.yaml > heads[].class_overrides: {arrow_left: path/to/finetuned.pt}` lets a fine-tuned class swap in without re-running the whole training pipeline. | ⬜ | After fine-tuning `arrow_left` weights, dropping the path into the config swaps them at runner startup; other classes' weights unchanged | `review/README.md` Phase 7, `training/README.md` Phase 7 |
| **End-to-end fine-tune verification** — script that takes a labeled-review batch, runs `HeadFineTuner`, swaps weights via `class_overrides`, re-runs inference on the same scenes, reports before/after recall on the targeted class. | ⬜ | Demonstrated improvement of ≥5pp recall on at least one fine-tuned class on a held-out production set | `review/README.md` Phase 7, `training/README.md` Phase 7 |

### Phase 9 — Change-detection stage

Phase 9 inserts a change-detection stage between confidence routing (high-conf branch) and the exporters. The runner is the orchestrator: it aggregates per-sample predictions into per-tile element lists, calls `change_detection.detect_changes`, and forwards the tagged elements to exporters. See [change_detection/README.md](../change_detection/README.md) for the diff contract.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Per-tile aggregation** — predictions arrive per-`Sample`, but change detection is tile-scoped. Group predictions by tile bbox before calling the diff. | ⬜ | New `runner._group_predictions_by_tile(elements)` returns `dict[tile_id, list[MapElement]]`; integration test on multi-sample tile produces a single change-detection invocation per tile. | `change_detection/README.md` Phase 9 |
| **Runner stage hook** — call `change_detection.detect_changes(per_tile_predictions, cfg)` between high-conf split and `exporter.export(...)`. When `change_detection.existing_map_path` is `null`, the call short-circuits (every element tagged `NEW`). | ⬜ | New `pipeline.yaml > change_detection` block recognised; smoke test with `existing_map_path: null` produces output identical to Phase 8; smoke test with a synthetic existing map produces tagged elements. | `change_detection/README.md` Phase 9, `confidence/README.md` |
| **Incremental-export wiring** — when any exporter has `incremental: true`, runner asserts `change_detection.existing_map_path` is non-null, then dispatches to the exporter's incremental path. | ⬜ | Mismatched config raises a clear error at startup; matched config produces a Lanelet2 patch + NDS override JSON in `<out_dir>/export/`. | `export/README.md` Phase 9 |
| **Per-tile output paths** — incremental output is one patch file per tile (full-tile mode keeps the existing single-file-per-exporter convention). | ⬜ | `<out_dir>/export/lanelet2/<tile_id>.patch.osm` written per tile in incremental mode. | `export/README.md` Phase 9 |
| **Removal-candidate routing** — when `change_detection.allow_removals: false` and an element is classified `REMOVED`, runner appends it to the review queue with `kind=removal_candidate` instead of forwarding to the exporter. | ⬜ | Synthetic existing element with no prediction match → review-queue JSONL row with `kind=removal_candidate` and the existing geometry preserved; no delete in the export patch. | `review/README.md`, `change_detection/README.md` Phase 9 |
