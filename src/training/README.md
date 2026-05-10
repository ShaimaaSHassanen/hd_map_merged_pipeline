# `training/` — branch trainers + per-head fine-tuner

End-to-end training infrastructure. The ground branch trains end-to-end; the aerial branch model
code is still stubbed. This directory owns the loop, optimizer, checkpointing, and phase
scheduling.

## Trainers

| Trainer | File | Branch | Phases |
|---|---|---|---|
| `GroundTrainer` | [trainer_ground.py](trainer_ground.py) | `ground_2_5d` | `mae`, `weakly_supervised`, `supervised` (THMA-style) |
| `AerialTrainer` | [trainer_aerial.py](trainer_aerial.py) | `aerial_3d` | `teacher`, `distill` (knowledge distillation) |
| `HeadFineTuner` | [head_finetuner.py](head_finetuner.py) | any branch | Per-head fine-tune driven by review feedback |

All trainers share [trainer_base.py](trainer_base.py) for the standard PyTorch loop (DataLoader →
optimizer → forward → loss → backward → step → checkpoint).

### Pre-flight: `Branch.requires` validation

`BranchTrainer.fit()` runs `_validate_sample_against_requires()` once at the top of the loop —
it pulls one sample from `train_dataset` and checks every field declared in `branch.requires`
is populated (via `Sample.has_field`). If any are missing it raises `ValueError` before the
first batch — refusing to silently train on empty data. The companion module-level helper
`dataset_flags_from_requires(requires) -> dict[str, bool]` translates a branch's `requires`
list into the matching `DatasetConfig.enable_*` flags; `build_train_val_datasets` calls it
and overwrites the dataset config so a branch that needs `bev_image` automatically forces
`enable_bev=True`.

## Schedule (typical run)

**Ground branch:**
```bash
python scripts/pretrain_ground.py --phase mae --max-iters 20000
python scripts/pretrain_ground.py --phase weakly_supervised --max-iters 30000
python scripts/train.py --branch ground --max-iters 50000
```

**Aerial branch:**
```bash
python scripts/pretrain_aerial.py --phase distill --max-iters 30000
python scripts/train.py --branch aerial --max-iters 50000
```

Per-run knobs (`--max-iters`, `--dry-run`) override the YAML. `--phase <label>` /
`--run-name <name>` / `--resume-from <latest|none|name>` (with `--no-resume` shorthand)
control where this run lands under `<runs_dir>/<phase>/<run_name>/` and which prior run is
copy-loaded as cold-start weights — see [Run organization & auto-resume](#run-organization--auto-resume).

## Configuration

Composed layout under `configs/`:

| File | Owns |
|---|---|
| [configs/training.yaml](../../configs/training.yaml) | Shared `trainer:` defaults + `augmentation:` block |
| [configs/branches/ground.yaml](../../configs/branches/ground.yaml) / [aerial.yaml](../../configs/branches/aerial.yaml) | Branch arch (backbone variant, etc.) + `enabled_heads:` (list of `head:<element_type>:<class>` registry keys) |
| [configs/heads/<head>.yaml](../../configs/heads/) | Per-head `loss_weight` + constructor `kwargs` (including the optional `kwargs.dn` block parsed into [`DNConfig`](dn_training.py) by `setup._instantiate_head`) |
| [configs/datasets/<name>.yaml](../../configs/datasets/) | Intrinsic dataset properties; `split` set at runtime |
| [configs/decoders/{polyline,polygon,point_attrs,lane_graph}.yaml](../../configs/decoders/) | Stubs — fill in with the vector-decoder geometry work |

`scripts/train.py` (and the per-branch `pretrain_*.py` scripts) delegate to `training.setup.build_trainer(branch_cfg_path, ...)`, which composes `training.yaml` + the chosen `branches/<branch>.yaml` + `datasets/3dhd.yaml` + each per-head config. `core.config.load_config(path)` resolves transitive `includes:` blocks via `OmegaConf.merge` (see [core/README.md](../core/README.md)). `TrainerConfig.from_dict(training_cfg, max_iters_override=, dry_run_override=, loss_weights=, phase_override=, run_name_override=, resume_from_override=)` is the canonical builder; it folds in the assembled per-head loss weights and CLI overrides (including the run-organization flags from `--phase` / `--run-name` / `--resume-from`).

### `trainer.*` keys (`TrainerConfig` in [trainer_base.py](trainer_base.py))

| Key | Default | Meaning |
|---|---|---|
| `epochs` | `10_000` | Outer loop count — high sentinel; `max_iters` is the primary stop |
| `max_iters` | `null` | Iter-based termination (primary stop). CLI `--max-iters` wins over YAML |
| `batch_size` | `2` | Per-DataLoader batch (point clouds stay ragged; only BEVs stack) |
| `num_workers` | `0` | DataLoader workers — bump for real training |
| `learning_rate` | `2e-4` | Adam LR |
| `weight_decay` | `0.0` | Adam weight decay |
| `grad_clip` | `5.0` | Max gradient norm; `null` to disable |
| `runs_dir` | `./logs` | Per-run root. Each run lands in `<runs_dir>/<phase>/<run_name>/{tb, checkpoints}/`. See [Run organization & auto-resume](#run-organization--auto-resume) |
| `phase` | `current` | Roadmap-phase label that groups runs (e.g. `phase_a`, `phase_b_dn`). CLI: `--phase` (also reads `$HD_MAP_PHASE`) |
| `run_name` | `null` | Per-run subfolder name; `null` → UTC timestamp (e.g. `20260509T184500`). CLI: `--run-name` |
| `resume_from` | `latest` | `"latest"` (auto-resume from most recent prior run in same phase) / `"none"` (cold start) / `"<run_name>"` (explicit). CLI: `--resume-from` / `--no-resume` |
| `save_every_n_steps` | `null` | Periodic latest-snapshot save (no val cost). `null` = end-of-epoch only |
| `track_best_metric` | `val_f1/macro` | Scalar key from `validate()` that drives `.best.pt` updates |
| `best_metric_mode` | `max` | `"max"` (higher = better) or `"min"` (e.g. for loss-tracking) |
| `log_every_n_steps` | `50` | Console-log cadence |
| `val_every_n_epochs` | `1` | Full-val cadence (epochs); scalars tagged under `val/*`; drives `.best.pt` |
| `val_every_n_steps_full` | `null` | If set, run the canonical full-val pass on a step boundary; tagged under `val/*`; drives `.best.pt`. Use when an epoch is too long for end-of-epoch to be the only canonical signal (multi-hour epochs) |
| `val_every_n_steps_subset` | `null` | If set, run a cheap subset val every N steps; tagged under `val_subset/*` so it doesn't poison the canonical `val/*` series. Skipped on steps where step-based full val also fires |
| `val_subset_size` | `64` | Sample cap for the subset val pass |
| `dry_run` | `false` | Bail before model-forward (smoke-test plumbing only) |
| `device` | `"auto"` | `"cuda"` / `"cuda:N"` / `"cpu"` / `"auto"` (cuda if available, else cpu). Prints `[trainer] device=<...>` at startup so silent CPU fallback is visible |
| `mixed_precision` | `true` | If `true` and `device` is cuda, wraps forward in `torch.amp.autocast(dtype=fp16)` + `GradScaler`. Halves activation memory — required to fit MiT-B2 + 6 ground heads on 8 GB |

### Tiered validation

Three cadences run side-by-side; set whichever match the training duration:

- **Full val (epochs)** every `val_every_n_epochs` epochs — canonical baseline metrics, scalars tagged under `val/*`. Drives `.best.pt` updates via `track_best_metric`.
- **Full val (steps)** every `val_every_n_steps_full` steps — same canonical full-val path on a step boundary, also tagged under `val/*` and best-tracked. Use when an epoch is too long for end-of-epoch to be the only canonical signal (multi-hour epochs).
- **Subset val** every `val_every_n_steps_subset` steps — caps batches at `ceil(val_subset_size / batch_size)`, scalars tagged under `val_subset/*`. Cheap live signal on long epochs without poisoning the canonical series. Skipped on steps where the step-based full val also fires (the full pass subsumes it).

The full-val + best-tracking recipe lives in `_run_full_val_and_track_best(val_loader, epoch, step)`; both the step-based and epoch-based triggers call through it. `validate()` accepts `subset_size: int | None`; `_run_validation()` re-tags the returned `val_*` keys onto either `val/*` or `val_subset/*` per the caller, preserving the family token (`loss` / `pr` / `re` / `f1` / `gt_count`) in the scalar name.

### Iter-based termination

`max_iters` is the primary stop condition. `epochs` defaults to `10_000` (high sentinel) so it rarely fires first; per-run YAML or `--max-iters N` sets the real bound. The trainer flushes a final `_save_all_components` when `max_iters` is hit.

## Run organization & auto-resume

Per-run artifacts (TB events + every component checkpoint) land in one self-contained folder
per training launch:

```
<runs_dir>/                       # ${HD_MAP_RUNS_DIR:-./logs}
└── <phase>/                      # roadmap-phase label, e.g. phase_b_dn, current
    └── <run_name>/               # default: UTC timestamp (20260509T184500); CLI: --run-name
        ├── tb/                   # TensorBoard event files
        └── checkpoints/          # categorized component .pt + .json siblings
```

The path resolver lives in [runs.py](runs.py) (`resolve_run_dir`, `resolve_resume_run`,
`resolve_resume_checkpoint_dir`, `find_latest_run_with_checkpoints`, `find_run`,
`default_run_name`). Constants `CHECKPOINTS_SUBDIR = "checkpoints"` and `TB_SUBDIR = "tb"`
keep the subfolder names in one place.

`BranchTrainer.__init__` resolves and caches `self.run_dir`, `self.tb_dir`, `self.ckpt_dir`,
and `self.resume_from_dir` once. It also creates the run dir up front so the SummaryWriter
has a place to write.

**Auto-resume contract.** When `resume_from = "latest"` (the default), a fresh launch picks
up the most recent prior run *with checkpoints* in the same phase, copy-loads its component
weights as cold-start, then writes its own fresh checkpoints into the new run's
`checkpoints/` subfolder — the prior run is never modified. `"none"` (or `--no-resume`)
forces every component to cold-start. An explicit `<run_name>` resumes from that exact run.
The current run's own dir is excluded from the search so its empty `checkpoints/` doesn't
self-resolve as the latest. Same `runs.py` resolver is used by inference / evaluation — see
[`pipeline.runner.build_runner_from_config`](../pipeline/runner.py) and
[`scripts/evaluate.py`](../../scripts/evaluate.py).

## Checkpoint conventions

Branches own their backbone via `Branch.named_components()` (yields `(category, name, module)` triples — defaults to `("backbones", branch.name, self.backbone)` when `self.backbone` exists). Heads / fusion / decoders are top-level and registered by the train script through the trainer's `top_level_components: dict[str, dict[str, nn.Module]]` argument. The free function `iter_trainable_components(branch, top_level_components)` (in [trainer_base.py](trainer_base.py)) is the shared walk for non-trainer callers.

[checkpoints.py](checkpoints.py) provides:

| Function | Writes / reads |
|---|---|
| `save_component(module, ckpt_dir, *, category, name, metadata=None)` | `<ckpt_dir>/<category>/<name>.pt` + `.json` sibling |
| `load_component(module, ckpt_dir, *, category, name, strict=False) -> bool` | Returns `False` (cold-start signal) when the file is missing — caller decides per-category fallback |
| `save_best(module, ckpt_dir, *, category, name, metric_value, metric_name, mode="max", metadata=None) -> bool` | `<ckpt_dir>/<category>/<name>.best.pt` + `.json` only when the metric improves on the previous best |
| `_write_metadata(...)` | Internal — single source of truth for the `.json` metadata shape |

`<ckpt_dir>` is always `<runs_dir>/<phase>/<run_name>/checkpoints/` — the trainer passes
`self.ckpt_dir` (resolved at init via `runs.resolve_run_dir`).

Disk layout under one run's `checkpoints/`:

```
<runs_dir>/<phase>/<run_name>/checkpoints/
├── backbones/
│   ├── ground_2_5d.pt          # latest snapshot
│   ├── ground_2_5d.best.pt     # best on tracked metric
│   ├── ground_2_5d.json        # metadata sibling for the latest
│   └── ground_2_5d.best.json   # metadata sibling for the best
├── heads/
│   ├── curbs.pt
│   ├── curbs.best.pt
│   ├── marking_line.pt
│   ├── marking_polygon.pt
│   └── marking_line_classifier/   # per-class classifier subcomponents
│       ├── solid.pt
│       ├── dashed.pt
│       └── stop_line.pt
├── fusion/                     # cross-attention parameters when set up as a top-level component
└── decoders/                   # PolylineDecoder / PolygonDecoder weights (one file per decoder)
```

The `.json` metadata sibling carries `{step, epoch, metric_name, metric_value, saved_at, ...}`. Cold-start (missing `.pt`) is per-category — backbones fall back to HF-pretrained init from the branch's `__init__`; heads / fusion / decoders fall back to fresh init. The trainer logs `[trainer] <category>/<name>.pt missing — cold-starting from module init` so a missing checkpoint is never silent.

`BranchTrainer` exposes the iteration / save helpers (`_iter_components`, `_load_all_components`, `_save_all_components`, `_save_best_components`); they all delegate to the free `iter_trainable_components` walker. On startup `_load_all_components` reads from `self.resume_from_dir / "checkpoints"` (the auto-resume source); every save then writes into `self.ckpt_dir` (this run's own folder).

## Losses

[losses.py](losses.py) provides shared building blocks:

- `focal_loss` — binary focal (Lin et al. 2017), default `α=0.25, γ=2`
- `smooth_l1` — Huber loss for regression
- `dice_loss` — for segmentation heads
- `dice_bce_loss` — Dice + BCE for binary segmentation
- `masked_per_class_bce` — mask-gated per-class BCE
- `masked_heading_cosine_loss` — `1 - cos(angle)` masked & averaged over a binary mask

[losses_perm.py](losses_perm.py) provides MapTR sec 3.3 permutation-equivariant primitives shared between the matcher and the loss:

- `min_l1_polyline(pred, gt)` / `min_l1_polygon(pred, gt)` — pairwise mean-L1 minimized over the equivalence class (forward/reverse for polylines; cyclic-rotation × reflection for polygons). `min_l1_perm_equivariant(..., geometry_kind=...)` dispatches between them.
- `best_perm_gt_polyline` / `best_perm_gt_polygon` (and `best_perm_gt(..., geometry_kind=...)`) — return the GT vertices reordered to the L1-best permutation. Threading the same alignment through L1 and edge-direction prevents the two losses from fighting each other.
- `edge_direction_loss(pred, gt_aligned, *, geometry_kind)` — `1 - mean(cos)` between consecutive edge vectors (closing edge included for polygons).
- `polygon_permutation_indices(K)` — cached `(2K, K)` permutation table.

[losses_set.py](losses_set.py) provides `set_prediction_loss(pred_presence_logits, pred_geometry, gt_geometry, matches, *, pred_class_logits=None, gt_class_per_sample=None, weight_edge_direction=0.5, geometry_kind="polyline", ...) -> dict[str, Tensor]` — the DETR-style loss every query-based head computes against [`fusion.hungarian_match_batch`](../fusion/hungarian.py)'s assignment. Returns `{"presence_matched", "presence_unmatched", "geometry", "edge_direction", ["class"], "total"}` so callers can log per-component scalars. The matched-pair geometry term aligns GT via `best_perm_gt(..., geometry_kind)`; the same aligned GT also feeds `edge_direction_loss` so the two terms agree on the parametrization. `geometry_kind` must match the kind passed to `hungarian_match_batch` (`"polyline"` for polyline heads; `"polygon"` for polygon heads). Each head's `_QueryHeadScaffold.compute_loss` runs:

1. `_attend(features_per_branch)` → decoded query tokens → `QueryDecoder` → `(presence_logits, geometry, [class_logits])`.
2. Per-sample `_build_targets(sample)` (`extract_polyline_targets` / `extract_polygon_targets` from [branches/ground/targets.py](../branches/ground/targets.py)) → `ElementTargets`.
3. `hungarian_match_batch(pred_geometry, gt_geometry_per_sample, geometry_kind=...)` → one-to-one assignment.
4. `set_prediction_loss(..., geometry_kind=...)` → scalar.

[dn_training.py](dn_training.py) provides the DN-DETR opt-in denoising path used by `_QueryHeadScaffold.compute_loss` when `dn.enabled and self.training` is True:

- `DNConfig` — dataclass bundling `enabled`, `groups` (`P`), `max_M`, `noise_scale_pos`, `loss_weight`. Defaults make DN a no-op. Constructed by `setup._instantiate_head` from the YAML `kwargs.dn` dict.
- `DNBatch` + `build_dn_queries(gt_geometry_per_sample, *, num_groups, max_M, noise_scale_pos, bev_half_extent_m, device, dtype)` — per-sample noised-GT centroid anchors padded to `(B, P*max_M)` plus the original (un-noised) GT vertices as the reconstruction target.
- `build_dn_attn_mask(num_matching, num_dn, *, device)` — static `(W, W)` self-attention mask blocking matching → denoising attention so denoising queries (which encode noised GT positions) can't leak the answer to the matching path.
- `dn_reconstruction_loss(...)` — perm-equivariant L1 on geometry + presence BCE (every valid DN slot is a real GT, by construction). Padded slots contribute nothing.

DN is purely training-time auxiliary supervision; `forward_inference` always strips it. Total loss = `matching_loss + dn.loss_weight * dn_reconstruction_loss["dn_total"]`.

`RoadTopologyHead` adds a deterministic post-decode endpoint-pairing pass for `RELATION` edges; only the polyline head is supervised. Aerial heads are planned to use `focal + smooth_L1` per 3DHDNet §IV-C.

## Metrics

[metrics.py](metrics.py) provides the validation-time metric surface:

- `per_class_pr_re_f1(predictions, gt_elements, thresholds=DEFAULT_THRESHOLDS)` — per-`kind`
  PR / RE / F1 across `MARKING_LINE`, `MARKING_POLYGON`, `CURB`. Greedy 1-to-1 matching using
  line distance, polygon IoU, or curb distance per the type's `MatchThresholds`.
- `topology_edge_pr_re_f1(predictions, gt_elements, thresholds=DEFAULT_THRESHOLDS)` —
  per-`relation_type` PR / RE / F1 for `MapElement(RELATION)` edges, matching by
  endpoint-pair distance + relation_type equality.
- `aggregate_metric_dicts(per_sample)` — mean across samples; missing keys are not
  zero-imputed.
- `compute_per_sample_metrics(predictions, gt_elements, thresholds=DEFAULT_THRESHOLDS)` —
  combines `per_class_pr_re_f1` and `topology_edge_pr_re_f1` for one sample, namespacing the
  edge metrics under `topology_<relation_type>` keys. Used by both `BranchTrainer.validate()`
  and `scripts/evaluate.py` so the matching logic stays in one place.
- `MatchThresholds` (frozen dataclass) — per-kind matching thresholds:
  `line_distance_m=0.5`, `curb_distance_m=0.5`, `polygon_iou=0.3`, `edge_endpoint_m=2.0`.
  `DEFAULT_THRESHOLDS` is the module-level default.

`BranchTrainer.validate()` calls both per sample and emits a flat dict with
`val_loss/<head>`, `val_pr/<kind>`, `val_re/<kind>`, `val_f1/<kind>`, plus
`val_pr/topology_<relation_type>` etc. for the topology head. `scripts/evaluate.py` runs the
same matching on a trained checkpoint and prints the aggregated table.

## Dry-run mode

`TrainerConfig.dry_run = True` short-circuits before model-forward — used by training smoke tests so the surrounding plumbing (DataLoader, optimizer, ckpt path setup) can be exercised without instantiating heavy backbones or hitting the aerial branch's `NotImplementedError`.

```bash
python scripts/train.py --branch ground --max-iters 1 --dry-run
```

## Roadmap Tasks

This section tracks training-loop work. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 0 — Per-class metrics in `validate()` (ground-branch MVP)

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Per-class precision / recall / F1 in `evaluate.py`** — geometric matching: distance-to-line for `MARKING_LINE` (per 3DHDNet §V-A criteria), IoU for `MARKING_POLYGON`, point distance for `CURB`. Match GT and predictions, compute confusion matrix per `kind`. | ✅ | Synthetic test: 5 GT polylines + 5 close predictions → F1 = 1.0; 5 GT + 5 random predictions → F1 ≈ 0 | `core.geometry`, `training.metrics` (`per_class_pr_re_f1`) |
| **Topology-edge precision / recall / F1 in `evaluate.py`** — match predicted `MapElement(RELATION)` edges to GT edges by endpoint-distance + `relation_type` equality. Reported separately from per-class line/polygon metrics so the weak Phase 0 topology baseline is legible. | ✅ | Synthetic Y-junction: 2 GT successor edges + 2 close predictions → edge F1 = 1.0; 2 GT + 2 random → edge F1 ≈ 0 | `core.geometry`, `training.metrics` (`topology_edge_pr_re_f1`), `branches/ground/README.md` Phase 0 (`road_topology` head) |
| **Wire metrics into `BranchTrainer.validate()`** — replace the per-head val-loss-only return value with `{val_loss/<head>: float, val_f1/<kind>: float, val_pr/<kind>: float, val_re/<kind>: float}`. Topology edges are namespaced under `val_f1/topology_<relation_type>` to avoid collision with line / polygon kinds. | ✅ | `validate()` returns the rich metrics dict; `fit()` logs them per epoch | None (within training/) |
| **`docs/baselines/phase_0.md`** — Markdown report committed after the first full training run: hyperparams, train/val loss curves (PNG), per-class F1/PR/RE table on val split. | 🟡 | File exists, has the metrics, can serve as comparison anchor for Phases 1+ — skeleton landed at [docs/baselines/phase_0.md](../../docs/baselines/phase_0.md), numbers pending the actual training run | `branches/ground/README.md` Phase 0 (training to convergence) |

### Phase 1 — Trainer awareness of cross-modal heads

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Trainer awareness of cross-modal heads** — `compute_batch_losses` runs each branch's `forward_features_batch` once (skipped when every enabled head sets `requires_branch_features=False`), builds `features_per_branch: dict[str, Tensor]` keyed by `modality_key(branch)`, then dispatches each head's `compute_loss(features_per_branch, samples)` from `top_level_components["heads"]` via `head_can_run`. | ✅ | One backbone-forward per branch per batch (or zero when every head is self-contained); per-head losses summed with `loss_weights`. Covered by `tests/training/test_query_dispatch.py` and `tests/heads/test_compute_loss.py`. | `branches/README.md` Phase 1; `fusion/README.md` Phase 1 |
| **MAE pre-training (ground)** — masked-patch reconstruction on unlabeled BEV crops. Discard decoder; keep encoder weights. Lands once the `forward_features` contract is stable. | ⬜ | MAE training produces an encoder checkpoint; loaded in supervised phase improves downstream F1 vs from-scratch baseline | `branches/ground/README.md` |
| **Weakly-supervised pre-training (ground)** — train on noisy single-trajectory labels with label-noise-tolerant losses. Drops between MAE and supervised phases. | ⬜ | Phase produces a checkpoint that outperforms the from-scratch baseline by ≥ 1 F1 point on at least one class | `branches/ground/README.md` |

### Phase 1 — Aerial-branch knowledge-distillation schedule

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Aerial branch knowledge-distillation phase** — teacher pass on aerial backbone produces `S_h` / `S_l` confidence sets; refined GT supervises a student model. THMA Eqs. 2-4. | ⬜ | Distillation phase produces a checkpoint whose val F1 ≥ teacher's on at least one element type | `branches/aerial/README.md` Phase 1 |

### Phase 1 — Modality dropout (folded into the aerial + camera branch landing)

**Recommended approach** (decided in roadmap discussion):
- **Inference**: auto from `Sample.modalities_present`. No config knob; running a branch on absent input is nonsensical.
- **Training**: BOTH paths active.
  - Auto-from-data is the *default*: when `Sample.modalities_present` lacks `camera`, the camera branch is skipped (and the camera-related heads get zero-features in attention).
  - Config-driven override: `training.dropout_p: dict[str, float]` enables ablation experiments (e.g. "drop camera 30% of the time even when it's present").
- **Group-level only**: drop the entire branch, never partial within a branch (no random per-pixel masks).

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`Sample.modalities_present: set[str]`** — populated by each dataset adapter. 3DHD: `{"ground", "aerial"}`. Production: `{"ground", "aerial", "camera"}`. | ⬜ | `data.sample` updated; existing tests pass; new test verifies the field is populated correctly per dataset | `data/README.md` Phase 1 |
| **Trainer skips absent branches** — `compute_batch_losses` only invokes `branch.forward_features_batch(...)` for branches in `modalities_present`. | ⬜ | Mixed-batch test: 1 sample without camera + 1 sample with camera → forward succeeds; per-batch gradient flows only through present-modality branches | `branches/<all>/README.md` Phase 1 |
| **Config dropout for ablation** — `training.dropout_p: {camera: 0.3}` randomly drops camera in 30% of training batches even when present. Inference path ignores this knob. | ⬜ | `dropout_p=1.0` reproduces auto-from-data behavior; `dropout_p=0.0` always uses the modality | None |
| **Cross-attention masking in fusion** — when a branch is dropped, its features are zero-length; the attention mask handles this gracefully (queries attend to remaining branches). | ⬜ | Forward with absent camera → camera-attending queries still produce sensible (degraded) outputs | `fusion/README.md` Phase 1 |

## What's wired today

- `BranchTrainer` loop (DataLoader, optimizer, grad-clip).
- Trainable-component contract: `Branch.named_components()` (yields backbone) + trainer's `top_level_components: dict[str, dict[str, nn.Module]]` (heads / fusion / decoders). Categorized save/load via `save_component` / `load_component` / `save_best` under `<runs_dir>/<phase>/<run_name>/checkpoints/<category>/<name>.{pt,best.pt,json}`. Cold-start fallback per category (backbone → HF init, heads / fusion / decoders → fresh init). Auto-resume copy-loads from the latest prior run in the same phase via [`runs.resolve_resume_run`](runs.py).
- Iter-based termination: `max_iters` is the primary stop; `epochs` defaults to a high sentinel (`10_000`).
- Tiered validation: `val_every_n_steps_subset` runs cheap subset val tagged under `val_subset/*`; `val_every_n_steps_full` and `val_every_n_epochs` run the canonical full val tagged under `val/*` and drive `.best.pt` via `track_best_metric` + `best_metric_mode` (shared `_run_full_val_and_track_best` helper). Subset val is skipped on steps where step-based full val also fires.
- Periodic snapshot save: `save_every_n_steps` writes the latest `.pt` for every component without running val.
- Composed config layout: `TrainerConfig.from_dict(training_cfg, max_iters_override=, dry_run_override=, loss_weights=)` builds from `configs/training.yaml > trainer:`; train scripts assemble `loss_weights` from each enabled head's `configs/heads/<head>.yaml > loss_weight`.
- Train-time augmentation wired through [`AugmentedDataset`](../data/augmented_dataset.py) (built from `configs/training.yaml > augmentation.bev`); val/test stay raw.
- Phase dispatch (`run_phase` on each subclass).
- Training-DB schema for active learning is owned by `review/training_db.py`.
- Feature-centric ground supervised path: `BranchTrainer.compute_batch_losses` calls `branch.forward_features_batch(samples)` once per batch (unless every enabled head sets `requires_branch_features=False` — see below), builds `features_per_branch={modality_key(branch): features}`, and dispatches each top-level head's `QueryHead.compute_loss(features_per_branch, samples)` via the shared `head_can_run(head, features_per_branch)` gate from [`branches.base`](../branches/base.py) (the `_QueryHeadScaffold` template owns the cross-attend / decode / Hungarian / set-prediction-loss body; `RoadTopologyHead` reuses it and adds endpoint pairing at inference).
- Branch-backbone skip path: `_features_per_branch_batch` short-circuits via `_any_enabled_head_requires_branch_features()` — when every enabled head is self-contained (`QueryHead.requires_branch_features = False`, e.g. `UnifiedSegHead` owning its own SegFormer encoder), the per-batch backbone forward is skipped entirely and `features_per_branch` arrives empty at every head. Same gate runs in `_predict_one_sample` for validation. Dominant per-step speed lever for unified-seg-only configurations.
- `BranchTrainer.fit()` consumes `loss_weights` from the assembled per-head dict, logs per-head loss every `log_every_n_steps`, and clips gradients across **all** trainable components (branch + every top-level head/fusion/decoder) via the shared `_iter_unique_parameters()` helper.
- `_set_train_mode(train: bool)` syncs `train()` / `eval()` across the branch and every top-level component.
- `BranchTrainer.validate()` builds per-sample predictions through `_predict_one_sample(sample)` — same feature-centric dispatch shape as training, so val and train share the same forward path.
- Device + precision: `__init__` resolves `config.device` via `_resolve_device()` (`"auto"` → cuda when available else cpu) and calls `branch.to(self.device)` (plus every `top_level_components` module) so the model lives where the data will arrive. Prints `[trainer] device=<...>` at startup. When `mixed_precision=True` and the device is cuda, `fit()` wraps the forward pass in `torch.amp.autocast("cuda", dtype=fp16)` and uses `GradScaler` for the backward — prints `[trainer] mixed_precision=fp16 (autocast on)` once.
- TensorBoard: `__init__` builds a `SummaryWriter` rooted at `self.tb_dir` (i.e. `<run_dir>/tb/`) and prints `[tensorboard] writing to <path>`. `_log_train_step()` writes per-step `train/loss/total`, `train/loss/<head>`, and `train/lr`; stdout cadence stays gated by `log_every_n_steps`. Validation metrics forward to TensorBoard once per validation pass under either `val/*` or `val_subset/*`.
- `BranchTrainer.validate()` accepts `subset_size: int | None` and uses `metrics.compute_per_sample_metrics()` (the helper that combines per-class + topology-edge matching with the `topology_<relation_type>` namespacing) so `evaluate.py` and the trainer's val loop share the exact same logic. Returns per-head val loss + per-`kind` precision/recall/F1 + per-`relation_type` topology edge metrics.
- MAE / weakly-supervised pre-training inner loops still raise `NotImplementedError` (Phase 1 tasks — slot in once the `forward_features` contract is stable).
- Aerial branch `compute_loss` is `NotImplementedError` (Phase 1 task).
- Per-class fine-tuner (`HeadFineTuner`) skeleton exists in `head_finetuner.py`; the architectural per-head fine-tune seam lands in Phase 3 (alongside the encoder / head / decoder split); the operational active-learning loop on top of it is Phase 5.
