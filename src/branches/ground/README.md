# `branches/ground/` — 2.5D ground branch

Registry name: **`ground_2_5d`**.

Operates on the 3-channel BEV image (intensity, max-z, min-z @ 0.05 m/px) to detect ground elements: curbs and ground markings (lines, polygons, arrows, crossings, …). Modeled after THMA's BEV branch (§"Automatic Ground Element Detection"), with a **detect-then-classify** architecture so per-class fine-tuning doesn't disturb the shared detector or other classes.

## Architecture: detect-then-classify

Five heads, all sharing the SegFormer backbone's feature pyramid:

```
                BEV (1024×1024×3)
                       │
                       ▼
              SegFormer (MiT-B2)
                       │
                       ▼
              feature pyramid F1..F4
                       │
   ┌───────────────────┼────────────────────┐
   ▼                   ▼                    ▼
curbs       marking_line_detector   marking_polygon_detector
                       │                    │
                       ▼                    ▼
              marking_line_classifier   marking_polygon_classifier
              (per-class binary         (per-class binary
               sigmoids, indep weights)  sigmoids, indep weights)
              · solid                   · pedestrian_crossing
              · dashed                  · chevron
              · stop_line               · arrow_left
                                        · arrow_straight
                                        · arrow_right
                                        · arrow_straight_left
                                        · arrow_straight_right
                                        · arrow_deflection_left
                                        · arrow_deflection_right
                                        · arrow_left_right
```

**Key invariant** (the [_classifier.py](heads/_classifier.py) `PerClassClassifier`): each per-class head is its own `nn.Conv2d(C, 1, 1)`. Independent weights; **no softmax coupling**. Adding a new class registers a new sub-module + fine-tunes only its weights. Detector and existing class classifiers stay frozen.

## Heads

| Registry name | File | Element type | What it emits / does |
|---|---|---|---|
| `ground_2_5d:curbs` | [heads/curbs.py](heads/curbs.py) | `CURB` | Single binary detector over `Curbs.json` (high + low). |
| `ground_2_5d:marking_line_detector` | [heads/marking_line.py](heads/marking_line.py) | `MARKING_LINE` | Binary mask: "any line-shaped marking pixel". Gates the classifier's loss. |
| `ground_2_5d:marking_line_classifier` | [heads/marking_line.py](heads/marking_line.py) | `MARKING_LINE` (with `attributes.kind`) | Per-class: `solid`, `dashed`, `stop_line`. |
| `ground_2_5d:marking_polygon_detector` | [heads/marking_polygon.py](heads/marking_polygon.py) | `MARKING_POLYGON` | Binary mask: "any polygon-shaped marking pixel". |
| `ground_2_5d:marking_polygon_classifier` | [heads/marking_polygon.py](heads/marking_polygon.py) | `MARKING_POLYGON` (with `attributes.kind`) | Per-class: `pedestrian_crossing`, `chevron`, 8 arrow types. |

### Why `stop_line` is under the line classifier (not polygon)

3DHD stores `stop_line` as a polygon in `Markings_Polygon_Ordinary.json`. We promote it to a centerline polyline at parse time (in [loaders/hd_map.py](../../loaders/hd_map.py) via the taxonomy's `polygon_to_line_kinds` rule) and route it through `marking_line_*`. Reasons:

- A stop line is visually a thick solid line oriented perpendicular to driving direction — it shares features with `solid` lines.
- Putting it under the line detector means more training data for that detector and simpler classifier output (a single class can be predicted by orientation + thickness).
- The original polygon vertices are preserved on `attributes.source_polygon_utm` for fidelity.

The polygon dataset's stop_line is the only conversion of this kind today. To add another (e.g. a future dataset stores `chevron` as polylines), update that dataset's taxonomy.

## Configuration — `configs/branches/ground.yaml`

| Key | Default | Meaning |
|---|---|---|
| `name` | `ground_2_5d` | Branch registry name |
| `backbone_variant` | `MiT-B2` | SegFormer encoder variant |
| `enabled_heads` | `[curbs, marking_line_detector, marking_line_classifier, marking_polygon_detector, marking_polygon_classifier]` | Which heads to instantiate |
| `heads.<name>.enabled` | `true` | Per-head opt-in |
| `heads.marking_line_classifier.classes` | `[solid, dashed, stop_line]` | Per-class binary heads to register |
| `heads.marking_polygon_classifier.classes` | (10 classes — see config) | Per-class binary heads to register |

Per-class confidence thresholds live in `configs/pipeline.yaml > confidence.thresholds` keyed by `kind`. See [confidence/README.md](../../confidence/README.md).

## Implementation plan

### Backbone

[backbone.py](backbone.py) — **SegFormer** (MiT-B2 default). MVP: wrap HuggingFace `transformers.SegformerModel` (ImageNet-pretrained) with a small MLP decoder mimicking THMA's "lightweight MLP decoder". Output: per-pixel feature map at full resolution.

### Pre-training schedule (THMA-style)

1. **Self-supervised (MAE)** — masked-patch reconstruction on unlabeled BEV crops. Discard the decoder; keep the encoder weights.
2. **Weakly-supervised** — train on noisy single-trajectory labels with label-noise-tolerant losses.
3. **Supervised** — full multi-pass HD_Map labels. Multi-task loss with per-head weights.

[../../training/trainer_ground.py](../../training/trainer_ground.py) orchestrates the phases.

### Detectors

Each detector is a small MLP/conv head on the SegFormer feature pyramid producing a single-channel logit map at full resolution. Loss: `Dice + BCE`.

### Per-class classifiers

Each classifier is a `PerClassClassifier` ([heads/_classifier.py](heads/_classifier.py)) with one `Conv2d(C, 1, 1)` per class. Independent weights. Loss: per-class focal-BCE, **masked to detector-positive pixels** so unrelated background pixels don't flood the gradient.

### Inference flow

1. Backbone → feature pyramid.
2. Detector → binary mask → connected components = candidate instances.
3. Per-instance, run all per-class classifiers; per-class score = mean over instance pixels.
4. Argmax (with per-class threshold) assigns the instance's `kind`.
5. Rasterize instance back to polyline (line) / polygon (polygon), back-project to UTM via `Sample.sample_pose`, emit `MapElement`.

### Adding a new ground-marking class

```bash
# 1. Add to the appropriate classifier's class list in configs/branches/ground.yaml.
# 2. Add a per-class threshold to configs/pipeline.yaml > confidence.thresholds.
# 3. (If needed) add a kind mapping to the dataset's taxonomy under loaders/taxonomies/.
# 4. Fine-tune only the new class's classifier weights:
python scripts/train_head.py --config configs/training/finetune_head.yaml \
    branch=ground_2_5d head=marking_line_classifier \
    head.new_class=double_solid
```

The detector and existing classifiers stay frozen; only the new class's `Conv2d` learns. See [_classifier.py::PerClassClassifier.freeze_all_except](heads/_classifier.py).

## What's wired today

- [backbone.py](backbone.py) — `SegFormerBackbone` over HuggingFace `transformers.SegformerModel` (MiT-B0…B5, ImageNet-pretrained by default) + all-MLP decoder. Returns `(B, decoder_channels, H, W)` at input resolution.
- [targets.py](targets.py) — UTM → VRF → BEV-pixel rasterizer. `build_targets_batch(samples, line_classes, poly_classes)` returns the per-head and per-class binary masks the trainer feeds into the losses. Frame matches `data/transforms/bev_project.project_to_bev`.
- [heads/_classifier.py](heads/_classifier.py) — `PerClassClassifier` shared helper with `add_class` / `freeze_class` / `freeze_all_except`.
- [heads/base.py](heads/base.py) — `GroundHead` with `branch_name` class attr + `bev_pixel_to_utm` static method (inverse of `targets.utm_to_bev_pixels`); `elements_from_mask` MVP polyline extractor used by all 5 heads' `forward_inference`.
- [heads/curbs.py](heads/curbs.py), [heads/marking_line.py](heads/marking_line.py), [heads/marking_polygon.py](heads/marking_polygon.py) — all 5 heads (`curbs`, `marking_line_detector`, `marking_line_classifier`, `marking_polygon_detector`, `marking_polygon_classifier`) implemented as 1×1 convs on the SegFormer feature map. Detectors share `training.losses.dice_bce_loss`; per-class classifiers share `training.losses.masked_per_class_bce` (gated by the detector target).
- [branch.py](branch.py) — `forward(sample)` runs the single-sample inference path; `forward_batch(bev)` runs the dense backbone+heads on a batched BEV tensor; `compute_loss_batch(samples)` rasterizes targets and returns `{head_name: scalar_tensor}` ready for `loss.backward()`. `compute_loss(sample)` delegates to the batch path.
- `transformers` is in [environment.yml](../../../environment.yml).
- Smoke tests under `tests/branches/` exercise the backbone forward, per-class classifier independence, and a single supervised step that reduces loss vs. its initial value.

## What's left

- `forward_inference` polyline extraction is the coarse `elements_from_mask` MVP (bounding-box → 2-vertex polyline). Real skeletonization → polyline tracing is follow-up work.
- Per-head loss weights from `configs/training/train_ground.yaml > loss_weights` are not yet applied in `compute_loss_batch` — the trainer currently sums losses uniformly.
- `BranchTrainer.fit()` still iterates per-sample inside the batch loop; switching it to call `compute_loss_batch` directly is the next refactor (see [training/README.md](../../training/README.md)).
- `GroundTrainer.validate()` is still a stub — real per-class precision/recall/F1 against val GT not implemented.
- MAE pre-training and weakly-supervised pre-training inner loops still raise `NotImplementedError` in [trainer_ground.py](../../training/trainer_ground.py).
- No real smoke train on 3DHD has been run yet; gradient flow has only been verified on synthetic samples.
