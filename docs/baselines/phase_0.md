# Phase 0 — Ground-branch MVP on 3DHD

Baseline-anchor doc for the first end-to-end ground-branch training run on the 3DHD CityScenes
train split.

> **Status**: superseded — the Phase 0 model used dense per-pixel mask heads (`Dice + BCE`
> detector + `masked-BCE` per-class classifier, mask post-processing → connected components →
> polyline). The current ground branch uses query-based detection: per-head learnable
> queries → cross-attention → per-query geometry decoder → Hungarian-matched set-prediction
> loss. The architectural shift means in-flight Phase 0 training numbers are **not
> comparable** to the post-shift model. The next training run produces the Phase 1 baseline
> in [phase_1.md](phase_1.md); the tables below are kept as a record of the dense-mask
> training schedule used during the MVP and should not be used for regression comparison.

## Run summary

| Field | Value |
|---|---|
| Date | TODO: `<run-date>` |
| Branch | `ground_2_5d` |
| Backbone | `MiT-B2`, ImageNet-pretrained |
| Train split | 3DHD `train` |
| Val split | 3DHD `val` |
| Total epochs | TODO: `<actual-epochs>` |
| Batch size | TODO: `<batch-size>` |
| Learning rate | TODO: `<lr>` |
| Optimizer | Adam, weight_decay = TODO |
| Grad-clip | TODO |
| Precision | TODO: `fp32` / `fp16-autocast` (the canonical baseline should be `fp32`; if `fp16-autocast` was used, note the GPU and re-run on a larger box for the apples-to-apples anchor before locking these numbers) |
| Hardware | TODO: `<GPU model + VRAM>`, driver `<X>`, torch `<version>` |
| Loss weights | see [`configs/training/train_ground.yaml`](../../configs/training/train_ground.yaml) (curbs / line / polygon = 1.0; classifiers = 0.5; road_topology = 0.3) |
| Checkpoint dir | TODO: `<ckpt-dir>` |

## Heads enabled

- `curbs`
- `marking_line_detector`
- `marking_line_classifier` — classes: `solid`, `dashed`, `stop_line`
- `marking_polygon_detector`
- `marking_polygon_classifier` — 10 classes (see config)
- `road_topology` — **acknowledged-weak baseline**, BEV-only

## Hyperparameters

Pulled from [`configs/training/train_ground.yaml`](../../configs/training/train_ground.yaml).
The training schedule was the default supervised phase only — MAE pre-training and
weakly-supervised stages still raise `NotImplementedError` (Phase 1 work — slot in once the `forward_features` contract is stable).

## Loss curves

TODO: paste/link a PNG of train loss + per-head loss vs. step. Suggested generation: log to a
TensorBoard event file from `BranchTrainer.fit()` and export via `tensorboard --logdir`.

## Per-class metrics on val

Geometric matching follows 3DHDNet §V-A (line distance, polygon IoU, point distance), implemented
in [`src/training/metrics.py`](../../src/training/metrics.py).

| Kind | Element type | Precision | Recall | F1 | GT count | Notes |
|---|---|---|---|---|---|---|
| `curb` | CURB | TODO | TODO | TODO | TODO | high + low curb merged |
| `solid` | MARKING_LINE | TODO | TODO | TODO | TODO | |
| `dashed` | MARKING_LINE | TODO | TODO | TODO | TODO | |
| `stop_line` | MARKING_LINE | TODO | TODO | TODO | TODO | promoted from polygon |
| `pedestrian_crossing` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `chevron` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_left` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_straight` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_right` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_straight_left` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_straight_right` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_deflection_left` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_deflection_right` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |
| `arrow_left_right` | MARKING_POLYGON | TODO | TODO | TODO | TODO | |

## Topology-edge metrics on val (the weak baseline)

Per-edge matching against GT lane-successor relations derived from
`Lanes_Ordinary.json` / `Lanes_Temporary.json` connectivity (see
[`_derive_lane_topology_relations`](../../src/loaders/hd_map.py)). Threshold: 2 m sum-of-endpoint
distance + `relation_type` equality.

| relation_type | Precision | Recall | F1 | GT count |
|---|---|---|---|---|
| `successor` | TODO | TODO | TODO | TODO |
| `merge` | TODO | TODO | TODO | TODO |
| `split` | TODO | TODO | TODO | TODO |

**Why this is expected to be low**: the `road_topology` head sees only the 3-channel BEV
(intensity + heights). Lane connectivity is governed by features outside the BEV's reach
(stop-bar termination → next-lane start, lane-change zones, intersection regions). Phase 2
introduces OSM road-graph and trajectory-density channels expected to lift this metric
substantially. The Phase 0 number recorded here is the floor Phase 2's ablation will be
measured against.

## How to reproduce

```bash
conda activate hdmp
export HD_MAP_DATASET_ROOT=/path/to/3dhd_cityscenes
export HD_MAP_CHECKPOINT_DIR=./checkpoints/phase_0

# Smoke-check the data layer first.
python scripts/prepare_dataset.py --config configs/dataset/3dhd_cityscenes.yaml --limit 5

# Train (supervised stage only — MAE / weakly-supervised are Phase 1 scope).
python scripts/train_ground.py --config configs/training/train_ground.yaml --phase supervised

# Evaluate against the val split with the trained checkpoints.
python scripts/evaluate.py --config configs/training/train_ground.yaml --split val
```

The `evaluate.py` output is the source of the metric tables above — paste them in once the run
finishes.

## Stability check

Acceptance criterion: per-class F1 stable across the last 3 epochs (no continuing decline).

| Kind | Epoch N-2 | Epoch N-1 | Epoch N | Δ |
|---|---|---|---|---|
| TODO | | | | |

## Known issues / caveats

- TODO: list anything observed during the run (data outliers, NaN losses, OOM, etc.).
