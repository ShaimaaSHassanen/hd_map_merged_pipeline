# Ground Branch Training Loop — Detect-then-Classify Heads + Lane Post-Processing

> **Status:** Stages 1 & 2 shipped. Stage 3 in progress.

## Status update

- **Stage 1 — schema + skeletons**: **DONE.** `LANE_MARKING` → `MARKING_LINE`; `STOP_LINE` /
  `ZEBRA_CROSSING` dropped from `ElementType` and live as `attributes.kind` values.
  `ThresholdConfig.for_element` precedence: `attributes.kind` → `element_type.value` →
  `default`. HD-map parser updated. 3 ground heads replaced with 5
  (`curbs`, `marking_line_detector`, `marking_line_classifier`, `marking_polygon_detector`,
  `marking_polygon_classifier`); `PerClassClassifier` shared helper landed. Per-dataset
  taxonomies live under `src/loaders/taxonomies/` (3DHD has its own; future datasets get their
  own file). `pytest -q` green.
- **Stage 2 — backbone + targets + first head end-to-end**: **DONE.** SegFormer backbone
  (`src/branches/ground/backbone.py`) over HuggingFace `transformers` MiT-B0…B5 with all-MLP
  decoder. Target rasterizer at `src/branches/ground/targets.py` (UTM polylines/polygons → BEV
  pixel masks; frame matches `data/transforms/bev_project`). Per-head losses (`curbs_loss`,
  `marking_line_detector_loss`, `marking_line_classifier_loss`, `marking_polygon_detector_loss`,
  `marking_polygon_classifier_loss`). `GroundBranch.forward` (single sample), `forward_batch`
  (batched), and `compute_loss_batch` are functional end-to-end; smoke tests prove gradient flow
  on synthetic data. `GroundHead` upgraded with `branch_name` class attr + `bev_pixel_to_utm`
  static method. `transformers` added to `environment.yml`.
- **Stage 3 — extend heads**: **IN PROGRESS.** All 5 heads register, but the inference path
  uses the coarse `elements_from_mask` MVP (bounding-box → 2-vertex polyline) — real
  skeletonization → polyline tracing is follow-up. `BranchTrainer.fit()` still iterates
  per-sample; refactor to call `compute_loss_batch` is pending. `GroundTrainer.validate()` is
  still empty. Per-class metrics (`evaluate.py`) not wired. No real smoke train on 3DHD has
  been run yet.
- **Stage 4 — pre-training schedules**: **PENDING.** `run_mae_phase` and
  `run_weakly_supervised_phase` raise `NotImplementedError`.

## Context

The ground branch (`ground_2_5d`) operates on the 2.5D BEV image to detect ground elements. Today it ships as a skeleton — three placeholder heads (`lane_marking`, `marking_attributes`, `stop_line_zebra`) with `forward` / `compute_loss` raising `NotImplementedError`. The training loop in `BranchTrainer` is wired through to the optimizer step but bails before the model forward.

We're now going to:

1. **Restructure heads** to a detect-then-classify architecture — shared detector backbone + independent per-class classifier weights, so adding a new ground-marking class later only fine-tunes that class's weights without touching the detector or other classes.
2. **Rename `LANE_MARKING` → `MARKING_LINE`** to match 3DHD's actual schema (`Markings_Line.json` covers lane markings *and* stop lines as polylines). Drop `STOP_LINE` / `ZEBRA_CROSSING` as ElementTypes — they become `kind` values inside `MARKING_LINE` / `MARKING_POLYGON`.
3. **Rework confidence thresholds** to key on `attributes.kind` first, falling back to `element_type` — so per-class thresholds (`arrow_left: 0.85`, `dashed: 0.65`, …) work naturally.
4. **Implement the supervised training loop end-to-end** for a single head as MVP (likely `marking_line` solid class) — backbone, target generation, loss, backward pass, validation metrics. Extend to other heads once the loop is proven.

Out of scope for this work (deferred to a later plan): the deterministic `lane_inference/` post-processor that derives lanes + topology from boundaries. See the "Deferred" section at the bottom of this doc for the rationale and design notes.

## Architecture decisions confirmed with user

| Decision | Choice |
|---|---|
| Arrow heads | Single multi-class head, **per-class binary classifiers** (independent weights, no softmax coupling). 8 arrow classes share one detector. |
| Solid/dashed lines | Same detect-then-classify pattern. Single `marking_line` detector, per-class classifier for `{solid, dashed, stop_line}`. |
| `chevron`, `zebra_crossing`, `stop_line` | Stay under the existing umbrella ElementTypes (`MARKING_POLYGON`, `MARKING_LINE`). Class info goes into `attributes.kind`. |
| Confidence thresholds | Per-class (e.g. `arrow_left`, `dashed`), not per-element-type. Lookup: `attributes.kind` first, fall back to `element_type.value`. |
| Lane / road topology | **Out of scope here.** Will be a deterministic post-process module (`lane_inference/`) added in a later plan. |
| Initial delivery | Staged MVP: one head end-to-end first, then extend. |

## Head architecture — detect then classify

```
                 BEV (1024×1024×3)
                         │
                         ▼
              SegFormer (MiT-B2) backbone
                         │
                         ▼
              feature pyramid F1..F4
                         │
   ┌─────────────────────┼──────────────────────┐
   ▼                     ▼                      ▼
curbs           marking_line_detector   marking_polygon_detector
(binary mask)   (binary mask:           (binary mask:
                "any line marking")     "any polygon marking")
                         │                      │
                         ▼                      ▼
                marking_line_classifier  marking_polygon_classifier
                (per-class binary       (per-class binary
                 sigmoids, sharing       sigmoids, sharing
                 features):              features):
                  • solid                 • arrow_left
                  • dashed                • arrow_straight
                  • stop_line             • arrow_right
                                          • arrow_straight_left
                                          • arrow_straight_right
                                          • arrow_deflection_left
                                          • arrow_deflection_right
                                          • arrow_left_right
                                          • zebra_crossing
                                          • chevron
                                          • (future classes)
```

**Key invariant**: each per-class classifier is a `nn.Module` with its own `1×1 conv → sigmoid`. Independent weights. Adding a new class = registering a new sub-module + fine-tuning only its weights. The detector and existing class classifiers never need retraining.

**At inference**:
1. Detector emits binary mask → connected components = candidate instances.
2. For each instance pixel, the classifier produces per-class probabilities.
3. Per-instance class = argmax of per-instance mean probabilities (with per-class threshold).
4. Geometry: rasterize the instance back to a polyline / polygon in VRF, then back-project to UTM via `Sample.sample_pose`.

## ElementType refactor

| Current | New |
|---|---|
| `LANE_MARKING` | `MARKING_LINE` (matches `Markings_Line.json`) |
| `STOP_LINE` | (dropped — becomes `kind="stop_line"` under `MARKING_LINE`) |
| `ZEBRA_CROSSING` | (dropped — becomes `kind="zebra_crossing"` under `MARKING_POLYGON`) |
| `MARKING_POLYGON` | unchanged |
| `CURB` | unchanged |
| `LANE` | kept in the enum for future use; **no head emits it during this work** (will be emitted by the deferred `lane_inference/` post-processor) |
| `RELATION` | unchanged |

`attributes.kind` becomes the primary discriminator for the routed elements; ElementType becomes the geometry-shape umbrella.

## Confidence threshold refactor

`ThresholdConfig` lookup logic changes:

```python
def for_element(element: MapElement) -> float:
    kind = element.attributes.get("kind")
    if kind and kind in self.thresholds:
        return self.thresholds[kind]
    return self.thresholds.get(element.element_type.value, self.default)
```

`pipeline.yaml > confidence.thresholds` becomes a flat dict keyed by either `kind` strings (preferred) or `ElementType` strings (fallback for elements without a `kind`).

## File-by-file changes

### Schema (high-blast-radius — do first)

1. **[src/core/element_types.py](../../src/core/element_types.py)** — rename `LANE_MARKING` → `MARKING_LINE`. Remove `STOP_LINE`, `ZEBRA_CROSSING`.
2. **[src/core/confidence.py](../../src/core/confidence.py)** — `ThresholdConfig.for_element(element)` (replaces `for_type`). Looks at `attributes.kind` first.
3. **[src/confidence/router.py](../../src/confidence/router.py)** — call `for_element(el)` instead of `for_type(el.element_type)`.
4. **[src/loaders/hd_map.py](../../src/loaders/hd_map.py)** — update parsers:
   - `Markings_Line.json` entries are `MARKING_LINE` with `attributes.kind` derived from the JSON's `cls` / `subtype` field. Stop lines become `kind="stop_line"`.
   - `Markings_Polygon_Ordinary.json` entries with `kind="zebra"` / `"emergency"` / `"stop"` — stop being mapped to `STOP_LINE` (no longer exists); use `MARKING_POLYGON` with `kind` from JSON.
   - `Markings_Polygon_Arrow.json` → `MARKING_POLYGON` with `attributes.kind = arrow_<subtype>`.

### Heads (replace 3 with 5)

Delete:
- `src/branches/ground/heads/lane_marking.py`
- `src/branches/ground/heads/marking_attributes.py`
- `src/branches/ground/heads/stop_line_zebra.py`

Create:
- **[src/branches/ground/heads/curbs.py](../../src/branches/ground/heads/curbs.py)** — single binary head; emits `MapElement(CURB)`.
- **[src/branches/ground/heads/marking_line.py](../../src/branches/ground/heads/marking_line.py)** — contains both `MarkingLineDetector` and `MarkingLineClassifier` (with per-class sub-modules). Registered as two separate heads (`ground_2_5d:marking_line_detector`, `ground_2_5d:marking_line_classifier`) since the registry is one-class-per-name.
- **[src/branches/ground/heads/marking_polygon.py](../../src/branches/ground/heads/marking_polygon.py)** — same shape: `MarkingPolygonDetector` + `MarkingPolygonClassifier`.
- **[src/branches/ground/heads/_classifier.py](../../src/branches/ground/heads/_classifier.py)** — shared helper: `PerClassClassifier(in_channels, class_names)` that holds an `nn.ModuleDict` of `nn.Conv2d(in_channels, 1, 1)` per class, supports `freeze_class(name)` / `add_class(name)` / `forward(features) -> dict[name, sigmoid_logits]`.

### Backbone

- **[src/branches/ground/backbone.py](../../src/branches/ground/backbone.py)** — implement `SegFormerBackbone`. MVP: wrap HuggingFace `transformers.SegformerModel` (mit-b2 pretrained on ImageNet) with a small MLP decoder mimicking THMA's "lightweight MLP decoder". Output: per-pixel feature map at full resolution (after upsample).
- Add `transformers` to [environment.yml](../../environment.yml).

### Target generation

- **[src/branches/ground/targets.py](../../src/branches/ground/targets.py)** — new module. Functions:
  - `rasterize_polyline(geometry, sample_pose, image_size, resolution_m, line_width_px) -> np.ndarray` — bresenham-style line drawing with width.
  - `rasterize_polygon(geometry, sample_pose, image_size, resolution_m) -> np.ndarray` — polygon fill.
  - `build_targets(sample, head_config) -> dict[str, torch.Tensor]` — for the trainer; returns `{"curbs_mask": ..., "marking_line_mask": ..., "marking_line_classes": {"solid": ..., "dashed": ..., ...}, "marking_polygon_mask": ..., "marking_polygon_classes": {...}}`. UTM → VRF → BEV pixel coordinates use `Sample.sample_pose` (yaw + UTM origin).

### Branch + losses

- **[src/branches/ground/branch.py](../../src/branches/ground/branch.py)** — wire `forward(sample)` and `compute_loss(sample)`:
  - Forward: BEV → backbone → feature pyramid → head dispatch → list[MapElement] (with VRF→UTM back-projection).
  - Compute loss: build targets, run heads, sum per-head losses (Dice + BCE for detectors; per-class focal-BCE for classifiers, masked to detector-positive pixels). Returns `dict[head_name, scalar_tensor]`.
- **[src/training/losses.py](../../src/training/losses.py)** — already has `focal_loss`, `smooth_l1`, `dice_loss`. Add a small `masked_bce` helper for the per-class classifier (only contributes loss where the detector target is positive, so unrelated pixels don't flood the gradient).

### Trainer

- **[src/training/trainer_base.py](../../src/training/trainer_base.py)** — currently iterates per-sample because point clouds are ragged. For ground training the BEV is dense; switch to a true batched forward (`branch.compute_loss_batched(batch)`) when `batch["bev_image"]` is provided. Keep the per-sample fallback for branches that genuinely need it.
- **[src/training/trainer_ground.py](../../src/training/trainer_ground.py)** — fill in `validate(val_loader)`: run the branch on the val split, compute per-class precision/recall/F1 (3DHDNet §V-A definitions: distance-to-line + z-overlap matching for line geometry; IoU for polygon geometry). Write `metrics.json` per epoch.

### Configs

- **[configs/branches/ground.yaml](../../configs/branches/ground.yaml)** — replace `enabled_heads` with new list:
  ```yaml
  enabled_heads:
    - curbs
    - marking_line_detector
    - marking_line_classifier
    - marking_polygon_detector
    - marking_polygon_classifier
  heads:
    marking_line_classifier:
      classes: [solid, dashed, stop_line]
    marking_polygon_classifier:
      classes:
        - arrow_left
        - arrow_straight
        - arrow_right
        - arrow_straight_left
        - arrow_straight_right
        - arrow_deflection_left
        - arrow_deflection_right
        - arrow_left_right
        - zebra_crossing
        - chevron
  ```
- **[configs/training/train_ground.yaml](../../configs/training/train_ground.yaml)** — flesh out trainer schedule (already has placeholders; add `loss_weights` per head).
- **[configs/pipeline.yaml](../../configs/pipeline.yaml)** > `confidence.thresholds` — flat dict keyed by `kind`:
  ```yaml
  confidence:
    default: 0.7
    thresholds:
      curb: 0.7
      solid: 0.65
      dashed: 0.65
      stop_line: 0.7
      zebra_crossing: 0.7
      chevron: 0.7
      arrow_left: 0.85
      arrow_straight: 0.85
      # ... 6 more arrow classes
      pole: 0.75
      traffic_sign: 0.85
      traffic_light: 0.85
      construction_obstacle: 0.6
      construction_site: 0.6
      lane: 0.75
      relation: 0.8
  ```

### Mermaid diagram update (in [README.md](../../README.md))

Replace the 3-head ground subgraph with the new 5-head detect-then-classify structure. The lane-inference subgraph from the previous architecture is **removed** — it'll be added back when the post-processor lands in a later plan.

```mermaid
graph LR
    RawData[Raw 3DHD CityScenes LiDAR & Trajectory] --> PreProc{Pre-processing}
    PreProc --> VoxelGen[3D Voxelization 40cm Cubic Voxels]
    PreProc --> BEVGen[2.5D BEV Generation: 3-Channel Image]

    subgraph "2.5D Ground Branch (SegFormer)"
        BEVGen --> SSL[MAE Pre-training]
        SSL --> SegBackbone[SegFormer Encoder]
        SegBackbone --> WeaklySupervised[Weakly Supervised Fine-Tuning]
        WeaklySupervised --> CurbsHead[Curbs Detection]
        WeaklySupervised --> MLineDet[Marking-Line Detector]
        WeaklySupervised --> MPolyDet[Marking-Polygon Detector]
        MLineDet --> MLineClf[Marking-Line Classifier<br/>solid / dashed / stop_line]
        MPolyDet --> MPolyClf[Marking-Polygon Classifier<br/>arrows / zebra / chevron]
    end

    subgraph "3D Aerial Branch (3DHDNet)"
        VoxelGen --> KD[Knowledge Distillation]
        KD --> 3DBackbone[3D Convolutions]
        3DBackbone --> SignHead[Traffic Sign]
        3DBackbone --> PoleHead[Pole-like Objects]
        3DBackbone --> CSHead[Construction Obstacles]
    end

    subgraph "Modular Fine-Tuning & QA"
        CurbsHead & MLineDet & MLineClf & MPolyDet & MPolyClf --> GroundOut[Ground Annotations]
        SignHead & PoleHead & CSHead --> AerialOut[Aerial Annotations]
        GroundOut & AerialOut --> ConfCheck{Confidence Scoring per-class}
        ConfCheck -- High Conf --> ProdLine[Production HD Map]
        ConfCheck -- Low Conf --> Expert[Human Expert Review]
        Expert --> FeedbackLoop[Per-class fine-tune<br/>detector frozen]
    end

    ProdLine --> FinalOutput[Final: NDS / Lanelet2]
```

### READMEs to update

- [README.md](../../README.md) — mermaid + status section.
- [src/core/README.md](../../src/core/README.md) — ElementType table change.
- [src/loaders/README.md](../../src/loaders/README.md) — mention how `Markings_*.json` map to `MARKING_LINE` / `MARKING_POLYGON` with `kind`.
- [src/branches/README.md](../../src/branches/README.md) — branch table head list.
- [src/branches/ground/README.md](../../src/branches/ground/README.md) — full rewrite of Heads section + Implementation plan now that detect-then-classify is the architecture; document target gen + per-class fine-tune workflow.
- [src/training/README.md](../../src/training/README.md) — add the per-head loss weights config.
- [src/confidence/README.md](../../src/confidence/README.md) — kind-vs-element-type lookup table; update threshold defaults.
- [src/pipeline/README.md](../../src/pipeline/README.md) — no change to stages (lane inference deferred).
- [.claude/CLAUDE.md](../../.claude/CLAUDE.md) — note the detect-then-classify convention as a rule for future ground heads.

### Tests to add / update

- [tests/core/test_element.py](../../tests/core/test_element.py) — update `LANE_MARKING` references → `MARKING_LINE`. Add a test that `STOP_LINE` / `ZEBRA_CROSSING` are no longer ElementType members.
- [tests/core/test_descriptor.py](../../tests/core/test_descriptor.py) — same renames.
- `tests/core/test_confidence_lookup.py` — **new**: `ThresholdConfig.for_element` prefers `attributes.kind` over `element_type`.
- [tests/loaders/test_hd_map.py](../../tests/loaders/test_hd_map.py) — assert `Markings_Line.json` produces `MARKING_LINE` with `attributes.kind` populated.
- `tests/branches/test_per_class_classifier.py` — **new**: synthetic feature map → classifier → assert per-class outputs are independent (perturbing one class's weights doesn't change another class's outputs).
- `tests/branches/test_targets.py` — **new**: `rasterize_polyline` produces a non-empty mask for a synthetic polyline through the BEV center.
- `tests/branches/test_ground_branch_smoke.py` — **new**: build the ground branch with all 5 heads, run forward on a random `(1, 3, 1024, 1024)` BEV tensor, assert per-head output shapes / element-list types.
- `tests/training/test_trainer_ground_step.py` — **new**: one supervised training step on a single synthetic sample reduces the loss vs. its initial value.
- [tests/branches/test_registry_population.py](../../tests/branches/test_registry_population.py) — update head-name list.
- [tests/pipeline/test_runner_smoke.py](../../tests/pipeline/test_runner_smoke.py) — update for the renamed ElementType.

## Staged execution plan (delivery order)

**Stage 1 — schema + skeletons (low risk, blast-radius high so do first):**
1. ElementType rename (`LANE_MARKING` → `MARKING_LINE`; drop `STOP_LINE` + `ZEBRA_CROSSING`)
2. `ThresholdConfig.for_element` rewrite + tests
3. HD-map parser updates
4. Replace 3 ground head files with 5 skeletons (still `NotImplementedError`)
5. Update mermaid + READMEs + most tests
6. Run pytest — must stay green

**Stage 2 — backbone + target gen + first head end-to-end (proof-of-concept):**
7. SegFormer backbone wrapper (HuggingFace mit-b2)
8. `targets.py` rasterizer (polyline + polygon)
9. `PerClassClassifier` shared helper
10. Wire `marking_line` (detector + 1 class: `solid`) all the way through `forward` + `compute_loss`
11. Switch `BranchTrainer` to true-batched forward when BEV is dense
12. Single-class validation metrics
13. Smoke train: 5 iters on real 3DHD train split, confirm loss decreases

**Stage 3 — extend heads:**
14. Add `dashed`, `stop_line` classes to `marking_line_classifier`
15. Add `curbs` head
16. Add `marking_polygon` detector + arrow classes
17. Add `zebra_crossing`, `chevron` classes
18. Full per-class metrics

**Stage 4 — pre-training schedules (deferred):**
19. MAE pre-training inner loop (`run_mae_phase`)
20. Weakly-supervised pre-training (`run_weakly_supervised_phase`)

We commit after each stage. Stages 1–3 are the minimum for "ground branch trains end-to-end on real data". Stage 4 follows.

**Out of scope (future plan): lane post-processor (`lane_inference/`).** See the "Deferred" discussion at the bottom of this doc.

## Critical files to get right first

1. [src/core/element_types.py](../../src/core/element_types.py) — rename ripples through everything.
2. [src/core/confidence.py](../../src/core/confidence.py) + [src/confidence/router.py](../../src/confidence/router.py) — per-class threshold lookup.
3. [src/loaders/hd_map.py](../../src/loaders/hd_map.py) — schema migration of GT data.
4. `src/branches/ground/heads/_classifier.py` — `PerClassClassifier` is the load-bearing abstraction for the whole detect-then-classify pattern.
5. `src/branches/ground/targets.py` — bridge between UTM GT and BEV pixel masks; everything downstream depends on these being correct.
6. [src/branches/ground/branch.py](../../src/branches/ground/branch.py) — orchestrates backbone + heads + target gen + losses.

## Verification

Stage-by-stage:

| Stage | Verification |
|---|---|
| 1 | `pytest -q` green; `python -c "from core.element_types import ElementType; assert not hasattr(ElementType, 'STOP_LINE')"`; mermaid renders. |
| 2 | `pytest tests/branches/test_ground_branch_smoke.py` — backbone forward + 1 head; `pytest tests/training/test_trainer_ground_step.py` — loss decreases on synthetic sample; `python scripts/train_ground.py --config configs/training/train_ground.yaml --max-iters 5 --phase supervised` — runs on real 3DHD without crashing, loss is finite. |
| 3 | All 5 heads return non-empty MapElement lists in `forward`; `scripts/evaluate.py` reports F1 per class on val split. |
| 4 | MAE phase reduces reconstruction loss on a held-out split; weakly-sup phase improves over from-scratch baseline by ≥ 1 F1 point on at least one class. |

## Deferred / discussion: leveraging 3DHD's lane GT

> The user noted that 3DHD includes lane GT (`Lanes_Ordinary.json` + `Lanes_Temporary.json` with width / class / connection_type / successors, plus `Relations.json`). How can we use this without coupling the architecture to it?

Three patterns, in increasing coupling:

**Pattern 1 — Evaluation only (Phase 1, in scope above):** GT lanes are the gold standard we measure against. `scripts/evaluate_lane_inference.py` reports predicted-centerline vs GT-centerline IoU + topology-graph-edit-distance on the val split. Post-processor stays pure deterministic.

**Pattern 2 — Hyperparameter tuning (Phase 2, after Stage 4 lands):** the post-processor has 5–10 free params (lane width range 2.5–4.5 m, longitudinal sample step, gap tolerance, parallel tolerance, …). Treat lane F1 against GT as the objective; grid search or Bayesian opt on the train split. Still deterministic at inference; GT informs *parameters* only. Cheap, transparent, transferable to Qatar production.

**Pattern 3 — Learnable refinement (Phase 3, optional):** add a small refinement head that takes the deterministic post-processor's lane centerlines as a draft and adjusts vertex positions / fills gaps using BEV features. Supervised by GT lane centerlines. Inference-time refinement is *additive* — can be disabled via config; deterministic baseline still works without it.

`Relations.json` (sign↔lane / light↔lane) follows the same pattern stack: deterministic spatial-proximity rules in `lane_inference/topology.py`; tune the proximity threshold in Phase 2; learnable association head only if proximity rules plateau in Phase 3.

**We deliberately don't add a learnable lane head as a primary path.** Lanes are derivable from boundaries; a CNN that hallucinates a lane where no marking exists is worse than no lane in HD-map production.

Recommendation: Pattern 1 lands as part of Stage 4. Pattern 2 is a 1–2 day exercise after that, high payoff. Pattern 3 only if Pattern 2 plateaus — measure first, model second.
