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
| `branch` | Branch config: `name` + `enabled_heads` + branch-specific extras (e.g. `backbone_variant` for ground) |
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
| `val_every_n_epochs` | `1` | Validation cadence |
| `max_iters` | `null` | Cap total iterations — useful for smoke runs |
| `dry_run` | `false` | If `true`, build everything but bail before model-forward (skips `NotImplementedError`) |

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

The runner loads the latest checkpoint per head at inference time via `Branch.load_weights(ckpt_dir)`.

## Losses

[losses.py](losses.py) provides shared building blocks:

- `focal_loss` — binary focal (Lin et al. 2017), default `α=0.25, γ=2`
- `smooth_l1` — Huber loss for regression
- `dice_loss` — for segmentation heads

Per-head losses combine these. Ground-branch detectors (`curbs`, `marking_line_detector`,
`marking_polygon_detector`) use `Dice + BCE`. The per-class classifiers
(`marking_line_classifier`, `marking_polygon_classifier`) use **detector-masked BCE** — per-class
BCE only contributes loss where the detector target is positive, so background pixels don't
flood the gradient. The classifier-loss helpers live alongside the heads in
`branches/ground/heads/marking_line.py` / `marking_polygon.py`. Aerial heads are planned to use
`focal + smooth_L1` per 3DHDNet §IV-C.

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

## What's left

- `BranchTrainer.fit()` still iterates per-sample inside the inner loop and calls
  `branch.compute_loss(sample)` one sample at a time. Refactor to call
  `GroundBranch.compute_loss_batch(samples)` so the dense BEV stack actually rides through one
  backbone forward per batch instead of B forwards.
- Real `validate()` implementation — `GroundTrainer.validate` is still a no-op; the base
  implementation returns `{}`. Should run `evaluate.py` metrics against val-split GT (RE/PR/F1
  per `kind`).
- MAE pre-training inner loop (ground branch) — `run_mae_phase` raises `NotImplementedError`.
- Weakly-supervised pre-training inner loop (ground branch) — `run_weakly_supervised_phase`
  raises `NotImplementedError`.
- Aerial branch trainer plumbs through but `AerialBranch.compute_loss` raises
  `NotImplementedError`; knowledge-distillation inner loop is also pending.
- Per-head loss weights (`configs/training/train_ground.yaml > loss_weights`) are not yet
  consumed by the ground branch's `compute_loss_batch`.
- No real smoke train on 3DHD has run yet — gradient flow is only verified on synthetic samples.
