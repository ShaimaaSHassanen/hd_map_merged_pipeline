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
list into the matching `DatasetConfig.enable_*` flags; `scripts/train_ground.py` and
`scripts/train_aerial.py` call it and overwrite the YAML dataset config so a branch that
needs `bev_image` automatically forces `enable_bev=True`.

## Schedule (typical run)

**Ground branch:**
```bash
python scripts/train_ground.py --config configs/training/train_ground.yaml --phase mae
python scripts/train_ground.py --config configs/training/train_ground.yaml --phase weakly_supervised
python scripts/train_ground.py --config configs/training/train_ground.yaml --phase supervised
```

**Aerial branch:**
```bash
python scripts/train_aerial.py --config configs/training/train_aerial.yaml --phase teacher
python scripts/train_aerial.py --config configs/training/train_aerial.yaml --phase distill
```

## Configuration

Training configs live in `configs/training/`. Three files: per-branch end-to-end (`train_ground.yaml`, `train_aerial.yaml`) and per-head review-driven fine-tune (`finetune_head.yaml`).

### `train_ground.yaml` / `train_aerial.yaml`

Top-level keys:

| Key | Meaning |
|---|---|
| `dataset` | Train-split dataset config (see [data/README.md#configuration](../data/README.md#configuration) for the full param list) |
| `val_dataset` | (Optional) val-split dataset config — same schema |
| `branch` | Branch config: `name` + `enabled_heads` (list of top-level head registry keys `head:<element_type>:<class>` post-PR-3c) + branch-specific extras (e.g. `backbone_variant` for ground); per-head constructor kwargs go under `branch.head_kwargs` keyed by the same registry keys |
| `trainer` | Training-loop config (see below) |
| `distillation` | (Aerial only) thresholds `T_low` / `T_high` for the GT-refinement step (THMA Eqs. 2-4) |

### `trainer.*` keys (`TrainerConfig` in [trainer_base.py](trainer_base.py))

| Key | Default | Meaning |
|---|---|---|
| `epochs` | `10` | Outer loop count |
| `batch_size` | `2` | Per-DataLoader batch (point clouds stay ragged; only BEVs stack) |
| `num_workers` | `0` | DataLoader workers — bump for real training |
| `learning_rate` | `2e-4` | Adam LR |
| `weight_decay` | `0.0` | Adam weight decay |
| `grad_clip` | `5.0` | Max gradient norm; `null` to disable |
| `ckpt_dir` | `./checkpoints` | Per-head checkpoints land at `<ckpt_dir>/<branch>/<head>.pt` |
| `log_every_n_steps` | `50` | Console-log cadence |
| `val_every_n_epochs` | `1` | Validation cadence (epochs) |
| `val_every_n_steps` | `null` | If set, also run validation every N training steps. Useful on long epochs (e.g. full 3DHD train at `batch_size: 1` is 57k iters) where you'd otherwise wait the entire epoch for val cards to appear in TensorBoard. Each pass scans the val_dataset, so don't set this absurdly low. |
| `max_iters` | `null` | Cap total iterations — useful for smoke runs |
| `dry_run` | `false` | If `true`, build everything but bail before model-forward (skips `NotImplementedError`) |
| `tensorboard_dir` | `null` | If set, writes per-step `train/loss/<head>` + `train/loss/total` + `train/lr` and per-epoch `val/val_loss/<head>` + `val/val_pr,re,f1/<kind>` + `val/val_pr,re,f1/topology_<relation_type>` + `val/val_f1/macro` + `val/val_f1/topology_macro` + `val/val_gt_count/<kind>` scalars to a timestamped subdirectory under this path. Same metrics as the baseline doc tables. Watch live with `tensorboard --logdir <tensorboard_dir>`. |
| `device` | `"auto"` | `"cuda"` / `"cuda:N"` / `"cpu"` / `"auto"` (cuda if available, else cpu). The trainer prints `[trainer] device=<...>` at startup so silent CPU fallback on a CUDA-capable box is visible. |
| `mixed_precision` | `true` | If `true` and `device` is cuda, wraps the forward pass in `torch.amp.autocast(dtype=fp16)` and uses `GradScaler`. Halves activation memory — required to fit MiT-B2 + 6 ground heads on an 8 GB GPU. Has negligible accuracy impact for this workload. |

### `finetune_head.yaml`

| Key | Meaning |
|---|---|
| `branch` | Branch registry name (e.g. `ground_2_5d`) |
| `head` | Head short-name (e.g. `marking_line_classifier`) |
| `training_db` | Path to the JSONL emitted by the review loop |
| `trainer` | Same `TrainerConfig` schema as above; LR usually smaller (`5e-5`) |

## Checkpoint conventions

Per-head `.pt` files under `<ckpt_dir>/<branch_name>/<head_name>.pt`, with sibling `<head_name>.json` carrying epoch/step/timestamp metadata. Example:

```
checkpoints/
├── ground_2_5d/
│   ├── curbs.pt
│   ├── curbs.json
│   ├── marking_line_detector.pt
│   ├── marking_line_classifier.pt
│   ├── marking_polygon_detector.pt
│   ├── marking_polygon_classifier.pt
│   └── ...
└── aerial_3d/
    ├── traffic_sign.pt
    ├── pole.pt
    └── construction.pt
```

PR-3c (landed) removed `Branch.load_weights`. PR-4 will introduce a `Branch.named_components`-based contract; in the interim, per-head checkpoints are loaded directly by the trainer via `training.checkpoints.load_checkpoint` and the runner skips weight loading until that lands.

## Losses

[losses.py](losses.py) provides shared building blocks:

- `focal_loss` — binary focal (Lin et al. 2017), default `α=0.25, γ=2`
- `smooth_l1` — Huber loss for regression
- `dice_loss` — for segmentation heads
- `dice_bce_loss` — Dice + BCE for binary segmentation; used by every per-pixel detector
- `masked_per_class_bce` — detector-gated per-class BCE for the `*_classifier` heads
- `masked_heading_cosine_loss` — `1 - cos(angle)` masked & averaged over a binary mask;
  used by the `road_topology` head's heading channels

Per-head losses combine these. Ground-branch detectors (`curbs`, `marking_line_detector`,
`marking_polygon_detector`) use `Dice + BCE`. The per-class classifiers
(`marking_line_classifier`, `marking_polygon_classifier`) use **detector-masked BCE** — per-class
BCE only contributes loss where the detector target is positive, so background pixels don't
flood the gradient. The classifier-loss helpers live alongside the heads in
[src/heads/marking_line.py](../heads/marking_line.py) / [src/heads/marking_polygon.py](../heads/marking_polygon.py). The `road_topology` head sums
`dice_bce_loss(affinity)` + `masked_heading_cosine_loss(heading)` (no learnable edge head — edges
are derived deterministically at inference; see [`branches/ground/README.md`](../branches/ground/README.md)
for the rationale). The `road_topology` head's source lives at [src/heads/road_topology.py](../heads/road_topology.py). Aerial heads are planned to use `focal + smooth_L1` per 3DHDNet §IV-C.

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
python scripts/train_ground.py --config <cfg> --max-iters 1 --dry-run
```

## What's wired today

- `BranchTrainer` loop (DataLoader, optimizer, grad-clip, per-epoch checkpoints).
- Phase dispatch (`run_phase` on each subclass).
- Per-head checkpoint save/load.
- Training-DB schema for active learning is owned by `review/training_db.py`.
- Ground branch supervised path: `GroundBranch.compute_loss` (single sample) and
  `compute_loss_batch` (batched) are both functional. Per-head losses (`curbs`,
  `marking_line_detector`, `marking_line_classifier`, `marking_polygon_detector`,
  `marking_polygon_classifier`) compute against rasterized BEV targets and produce gradients.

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
| **Trainer awareness of cross-modal heads** — `compute_loss_batch` runs each branch's `forward_features` once, then dispatches the union to all enabled heads (each head pulls from its `attend_to` subset). The `forward_features` ABC contract landed in PR-2 of Phase 1; PR-4 rewrites trainer dispatch to call it once per branch and route features to heads. | ⬜ | One backbone-forward per branch per batch (verified by counting backbone calls); per-head losses summed with `loss_weights` | `branches/README.md` Phase 1; `fusion/README.md` Phase 1 |
| **MAE pre-training (ground)** — masked-patch reconstruction on unlabeled BEV crops. Discard decoder; keep encoder weights. Lands once the `forward_features` contract is stable. | ⬜ | MAE training produces an encoder checkpoint; loaded in supervised phase improves downstream F1 vs from-scratch baseline | `branches/ground/README.md` |
| **Weakly-supervised pre-training (ground)** — train on noisy single-trajectory labels with label-noise-tolerant losses. Drops between MAE and supervised phases. | ⬜ | Phase produces a checkpoint that outperforms the from-scratch baseline by ≥ 1 F1 point on at least one class | `branches/ground/README.md` |

### Phase 4 — Aerial-branch knowledge-distillation schedule

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Aerial branch knowledge-distillation phase** — teacher pass on aerial backbone produces `S_h` / `S_l` confidence sets; refined GT supervises a student model. THMA Eqs. 2-4. | ⬜ | Distillation phase produces a checkpoint whose val F1 ≥ teacher's on at least one element type | `branches/aerial/README.md` Phase 4 |

### Phase 5 — Modality dropout

**Recommended approach** (decided in roadmap discussion):
- **Inference**: auto from `Sample.modalities_present`. No config knob; running a branch on absent input is nonsensical.
- **Training**: BOTH paths active.
  - Auto-from-data is the *default*: when `Sample.modalities_present` lacks `camera`, the camera branch is skipped (and the camera-related heads get zero-features in attention).
  - Config-driven override: `training.dropout_p: dict[str, float]` enables ablation experiments (e.g. "drop camera 30% of the time even when it's present").
- **Group-level only**: drop the entire branch, never partial within a branch (no random per-pixel masks).

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`Sample.modalities_present: set[str]`** — populated by each dataset adapter. 3DHD: `{"ground", "aerial"}`. Production: `{"ground", "aerial", "camera"}`. | ⬜ | `data.sample` updated; existing tests pass; new test verifies the field is populated correctly per dataset | `data/README.md` Phase 4 |
| **Trainer skips absent branches** — `compute_loss_batch` (or its query-based successor) only invokes `branch.forward_features(...)` for branches in `modalities_present`. | ⬜ | Mixed-batch test: 1 sample without camera + 1 sample with camera → forward succeeds; per-batch gradient flows only through present-modality branches | `branches/<all>/README.md` Phase 4 |
| **Config dropout for ablation** — `training.dropout_p: {camera: 0.3}` randomly drops camera in 30% of training batches even when present. Inference path ignores this knob. | ⬜ | `dropout_p=1.0` reproduces auto-from-data behavior; `dropout_p=0.0` always uses the modality | None |
| **Cross-attention masking in fusion** — when a branch is dropped, its features are zero-length; the attention mask handles this gracefully (queries attend to remaining branches). | ⬜ | Forward with absent camera → camera-attending queries still produce sensible (degraded) outputs | `fusion/README.md` Phase 5 |

## What's wired today

- `BranchTrainer` loop (DataLoader, optimizer, grad-clip, per-epoch checkpoints).
- Phase dispatch (`run_phase` on each subclass).
- Per-head checkpoint save/load via `training.checkpoints.load_checkpoint`/`save_checkpoint`.
- Training-DB schema for active learning is owned by `review/training_db.py`.
- Ground branch supervised path: `GroundBranch.compute_loss_batch` runs one backbone forward per batch and computes per-head losses against rasterized BEV targets. Gradient flow verified on real 3DHD samples (3-iter smoke train, loss decreased: 1.94 → 1.62).
- `BranchTrainer.fit()` calls `compute_loss_batch` (true-batched), consumes `loss_weights` from YAML, and logs per-head loss every `log_every_n_steps`.
- Device + precision: `__init__` resolves `config.device` via `_resolve_device()` (`"auto"` → cuda when available else cpu) and calls `branch.to(self.device)` so the model lives where the data will arrive. Prints `[trainer] device=<...>` at startup so silent CPU fallback on a CUDA-capable box is visible. When `mixed_precision=True` and the device is cuda, `fit()` wraps the forward pass in `torch.amp.autocast("cuda", dtype=fp16)` and uses `GradScaler` for the backward — prints `[trainer] mixed_precision=fp16 (autocast on)` once.
- TensorBoard: when `tensorboard_dir` is set, `__init__` builds a `SummaryWriter` under a timestamped subdirectory (prints `[tensorboard] writing to <path>`). `_log_train_step()` writes per-step `train/loss/total`, `train/loss/<head>`, and `train/lr` (every step — cheap, smoothing handled in the UI); stdout cadence stays gated by `log_every_n_steps`. `validate()`'s metrics dict is forwarded to TensorBoard once per validation epoch.
- `BranchTrainer.validate()` uses `metrics.compute_per_sample_metrics()` (one helper that combines per-class + topology-edge matching with the `topology_<relation_type>` namespacing) so `evaluate.py` and the trainer's val loop share the exact same logic. Returns per-head val loss + per-`kind` precision/recall/F1 + per-`relation_type` topology edge metrics, averaged across the val set.
- MAE / weakly-supervised pre-training inner loops still raise `NotImplementedError` (Phase 1 tasks — slot in once the `forward_features` contract is stable).
- Aerial branch `compute_loss` is `NotImplementedError` (Phase 4 task).
- Per-class fine-tuner (`HeadFineTuner`) skeleton exists in `head_finetuner.py`; full implementation is Phase 7.
