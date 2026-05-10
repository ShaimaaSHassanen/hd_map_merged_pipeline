# `branches/ground/` — 2.5D ground branch

Registry name: **`ground_2_5d`**.

Operates on the 3-channel BEV image (intensity, max-z, min-z @ 0.05 m/px) to detect ground elements: curbs and ground markings (lines, polygons, arrows, crossings, …). Modeled after THMA's BEV branch (§"Automatic Ground Element Detection"), with a **detect-then-classify-in-one-head** architecture: each query predicts (presence, geometry, per-class binary logits) so per-class fine-tuning doesn't disturb the shared queries / decoder or other classes.

## Architecture: query-based detect-then-classify

Four heads, all sharing the SegFormer backbone's feature pyramid:

```
                BEV (1024×1024×3)
                       │
                       ▼
              SegFormer (MiT-B2)
                       │
                       ▼
              feature pyramid F1..F4
                       │
   ┌───────────────────┼───────────────────┬─────────────────┐
   ▼                   ▼                   ▼                 ▼
head:curb    head:marking_line    head:marking_polygon   head:road_topology
(single-class      (per-class polyline:   (per-class polygon:    (single-class polyline,
 polyline)          presence + geometry    presence + geometry    plus post-decode
                    + per-class logits)    + per-class logits)    endpoint pairing for
                                                                  RELATION edges)
                  · solid               · pedestrian_crossing
                  · dashed              · chevron
                  · stop_line           · arrow_left
                                        · arrow_straight
                                        · arrow_right
                                        · arrow_straight_left
                                        · arrow_straight_right
                                        · arrow_deflection_left
                                        · arrow_deflection_right
                                        · arrow_left_right
```

**Key invariant** (`PerClassClassifier` in [src/heads/_classifier.py](../../heads/_classifier.py)): each per-class binary classifier is its own `nn.Linear(d_model, 1)` over the fused query token. Independent weights; **no softmax coupling**. Adding a class registers a new sub-module; fine-tuning a class only updates its own weights via `QueryHead.freeze_all_except_class(class_name)`.

## Heads

Heads live in the top-level [`src/heads/`](../../heads/README.md) package as `QueryHead` subclasses; ground branch is a pure feature extractor consumed via the `"ground"` modality key.

| Registry key | File | Element type | What it emits / does |
|---|---|---|---|
| `head:curb` | [src/heads/curbs.py](../../heads/curbs.py) | `CURB` | Single-class polyline queries → control-point polylines for high + low curbs from `Curbs.json`. |
| `head:marking_line` | [src/heads/marking_line.py](../../heads/marking_line.py) | `MARKING_LINE` (with `attributes.kind`) | Per-class polyline queries → presence + geometry + per-class logits. Classes: `solid`, `dashed`, `stop_line`. |
| `head:marking_polygon` | [src/heads/marking_polygon.py](../../heads/marking_polygon.py) | `MARKING_POLYGON` (with `attributes.kind`) | Per-class polygon queries. Classes: `pedestrian_crossing`, `chevron`, 8 arrow types. |
| `head:road_topology` | [src/heads/road_topology.py](../../heads/road_topology.py) | `LANE` (centerlines) + `RELATION` (lane successor / merge / split edges) | Single-class polyline queries decode lane centerlines; a post-decode endpoint-pairing pass builds `RELATION` edges. BEV-only baseline; Phase 3's OSM + trajectory channels are expected to lift this. |

`GroundBranch.__init__` is a pure feature-extractor constructor — `backbone_variant`, `bev_crop_size_px`, `backbone_pretrained`. Heads are top-level: the runner reads them from `configs/pipeline.yaml > heads:`, the trainer instantiates them directly from each `configs/heads/<head>.yaml` and registers them on `top_level_components["heads"]`. Loss bodies live on each head's `QueryHead.compute_loss(features_per_branch, samples)`.

### Why `stop_line` is under the line classifier (not polygon)

3DHD stores `stop_line` as a polygon in `Markings_Polygon_Ordinary.json`. We promote it to a centerline polyline at parse time (in [loaders/hd_map.py](../../loaders/hd_map.py) via the taxonomy's `polygon_to_line_kinds` rule) and route it through `marking_line_*`. Reasons:

- A stop line is visually a thick solid line oriented perpendicular to driving direction — it shares features with `solid` lines.
- Putting it under the line detector means more training data for that detector and simpler classifier output (a single class can be predicted by orientation + thickness).
- The original polygon vertices are preserved on `attributes.source_polygon_utm` for fidelity.

The polygon dataset's stop_line is the only conversion of this kind today. To add another (e.g. a future dataset stores `chevron` as polylines), update that dataset's taxonomy.

## Configuration

`GroundBranch` constructor params (passed via `configs/branches/ground.yaml` for trainer use; `configs/pipeline.yaml > heads:` is read top-level by the runner — see [pipeline/README.md](../../pipeline/README.md)):

| Key | Default | Meaning |
|---|---|---|
| `name` | `ground_2_5d` | Branch registry name |
| `backbone_variant` | `MiT-B2` | SegFormer encoder variant |
| `bev_crop_size_px` | `1024` (= `BEV_SIZE_PX`) | Center-crop the loaded `(B, 3, 1024, 1024)` BEV to `(B, 3, S, S)` before the backbone forward, where `S = bev_crop_size_px`. `1024` = no crop (canonical Phase 0 spec, ±25.6 m field of view). Smaller values trade FOV for ~quadratically less self-attention memory (`512` ≈ ±12.8 m, ~4× cheaper). Resolution stays at 0.05 m/px regardless. **Model-architecture knob — changing it changes baseline numbers**, so the canonical Phase 0 anchor on a larger box should leave it at 1024. |
| `backbone_pretrained` | `True` | Whether to initialize the SegFormer encoder from the HuggingFace pretrained weights (set `False` for from-scratch ablations). |

Per-class confidence thresholds live in `configs/pipeline.yaml > confidence.thresholds` keyed by `kind`. See [confidence/README.md](../../confidence/README.md).

## Implementation plan

### Backbone

[backbone.py](backbone.py) — **SegFormer** (MiT-B2 default). MVP: wrap HuggingFace `transformers.SegformerModel` (ImageNet-pretrained) with a small MLP decoder mimicking THMA's "lightweight MLP decoder". Output: per-pixel feature map at full resolution.

**Gradient checkpointing on the encoder is always on.** Self-attention at 1024×1024 input resolution dominates activation memory; checkpointing trades ~25 % more compute for ~30–40 % less activation memory, with bit-identical forward/backward math (zero impact on baseline numbers). `SegformerModel.gradient_checkpointing_enable()` is not exposed at the wrapper level in older `transformers` releases, so the constructor first tries that API and falls back to setting the inner `SegformerEncoder.gradient_checkpointing` flag directly.

### Pre-training schedule (THMA-style)

1. **Self-supervised (MAE)** — masked-patch reconstruction on unlabeled BEV crops. Discard the decoder; keep the encoder weights.
2. **Weakly-supervised** — train on noisy single-trajectory labels with label-noise-tolerant losses.
3. **Supervised** — full multi-pass HD_Map labels. Multi-task loss with per-head weights.

[../../training/trainer_ground.py](../../training/trainer_ground.py) orchestrates the phases.

### Heads

Each head is a `QueryHead` subclass with a learnable query bank, cross-attention onto the `"ground"` modality features, and a per-query decoder emitting `(presence, geometry, [class_logits])`. Loss is set-prediction via Hungarian matching. See [src/heads/README.md](../../heads/README.md) for the head-shape contract and [src/fusion/README.md](../../fusion/README.md) for the cross-attention / decoder / matcher modules.

### Inference flow

1. `forward_features(sample)` — backbone → SegFormer-decoded `(B, C, S, S)` feature tensor (after the BEV center-crop to `bev_crop_size_px`). The runner / trainer wrap this into `features_per_branch={"ground": tensor}` and dispatch to each top-level head's `forward_inference(features_per_branch, sample)` / `compute_loss(features_per_branch, samples)`.
2. Each head projects its modality tokens to `d_model`, augments with 2D sinusoidal positions, and cross-attends `(num_queries, d_model)` queries against them.
3. The decoder emits `(presence_logit, geometry_pts_vrf, [class_logits])` per query. Queries with `presence > presence_threshold` survive.
4. With-classes heads pick the highest-probability class; the kind is written to `attributes.kind`.
5. Vehicle-frame control points are back-projected to UTM via [core.vrf.vrf_to_utm](../../core/vrf.py) and emitted as `MapElement(geometry=Polyline3D|Polygon3D, ...)`.

### Adding a new ground-marking class

```bash
# 1. Append the class to the head's `classes:` list under configs/heads/marking_line.yaml
#    (or configs/heads/marking_polygon.yaml).
# 2. Add a per-class threshold to configs/pipeline.yaml > confidence.thresholds.
# 3. (If needed) add a kind mapping to the dataset's taxonomy under loaders/taxonomies/.
# 4. Fine-tune only the new class's classifier weights:
python scripts/train_head.py --config configs/training/finetune_head.yaml \
    branch=ground_2_5d head=head:marking_line \
    head.new_class=double_solid
```

Every other class's `nn.Linear`, the shared queries, and the shared geometry decoder stay frozen. See [QueryHead.freeze_all_except_class](../../branches/base.py) (default impl delegates to `PerClassClassifier.freeze_all_except` on `self.classifier`).

## What's wired today

- [backbone.py](backbone.py) — `SegFormerBackbone` over HuggingFace `transformers.SegformerModel` (MiT-B0…B5, ImageNet-pretrained by default) + all-MLP decoder. Always-on gradient checkpointing on the inner encoder (try `gradient_checkpointing_enable()`, fall back to the `SegformerEncoder.gradient_checkpointing` flag). Returns `(B, decoder_channels, H/4, W/4)` at SegFormer's natural stride-4 fused resolution. Query heads cross-attend over the flattened spatial extent — emitting at input resolution would multiply the attention-matrix size by 256 with no information gain (a bilinear upsample of stride-4 tokens encodes no new spatial detail). A future dense-mask consumer that needs input-res output can pass `output_size=bev.shape[-2:]` to the all-MLP decoder explicitly.
- [targets.py](targets.py) — per-element GT extractor. `extract_polyline_targets(sample, kinds, num_points, ...)` and `extract_polygon_targets(sample, kinds, num_points, ...)` (sharing the private `_extract_targets`) read `MapElement`s from the sample, transform UTM → VRF via [core.vrf.utm_to_vrf](../../core/vrf.py), drop elements outside the BEV crop extent, and resample each one to `num_points` evenly-spaced control points / vertices. Returns `ElementTargets(geometry=(M, num_points, 3), classes=[...])` consumed by Hungarian matching inside each head's `compute_loss`.
- The 4 ground-attending heads + the shared `_QueryHeadScaffold` / three concrete bases (`BEVPolylineQueryHead`, `BEVPolylineWithClassesQueryHead`, `BEVPolygonWithClassesQueryHead`) live canonically in the top-level [`src/heads/`](../../heads/README.md) package — see the heads README for the per-head registry-key table.
- [branch.py](branch.py) — `forward_features(sample)` returns the SegFormer-decoded `(1, C, S/4, S/4)` tensor for one sample (BEV → tensor → center-crop → backbone). `forward_features_batch(samples)` is the batched equivalent returning `(B, C, S/4, S/4)`. The loss is per-head: each `QueryHead.compute_loss(features_per_branch, samples)` builds its own per-element targets via `extract_polyline_targets` / `extract_polygon_targets`, runs Hungarian matching against query predictions, and the trainer's feature-centric `compute_batch_losses` drives them. All feature paths center-crop the loaded BEV to `bev_crop_size_px` (no-op when it equals 1024) via the private `_center_crop_bev` helper.
- `transformers` and `scipy` are in [environment.yml](../../../environment.yml) (`scipy.optimize.linear_sum_assignment` powers the Hungarian matcher).
- Smoke tests under `tests/branches/` exercise the backbone forward, query-decoder per-class independence, a single supervised step that reduces loss, and the road_topology head's gradient flow + non-empty-RELATION-list invariant.

## Roadmap Tasks

This section tracks task-level work that lands in `branches/ground/`. See the [root README Roadmap](../../../README.md#roadmap) for phase-level acceptance criteria and ordering.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 0 — Ground-branch MVP on 3DHD

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Train ground branch to convergence on 3DHD train split** — full multi-epoch run with the existing `train_ground.yaml`. Document the run in `docs/baselines/phase_0.md`: hyperparams, total epochs, train/val loss curves, per-class F1. | ⬜ | Training completes without crashing; per-class F1 stable across last 3 epochs (no continuing decline) | `training` (validate metrics), `loaders` (data loading), `evaluate.py` |
| **Implement `road_topology` head** — new `heads/road_topology.py` registered as `ground_2_5d:road_topology`. Architecture: 1×1 conv from feature pyramid → 3 channels (road affinity logit + heading-sin + heading-cos). Post-process: threshold + skeletonize → centerlines; connect endpoints across centerlines using heading similarity + spatial proximity → `MapElement(RELATION)` edges with `attributes.relation_type ∈ {successor, merge, split}`. Centerlines emitted as `MapElement(LANE)` side-output. | ✅ | Head registers; `forward_inference` returns a non-empty (possibly nonsense) RELATION list on a synthetic BEV; gradient flow verified | `core.element_types` (added `RelationType` enum), `loaders.hd_map` (lane-successor synthesis from `Lanes_*.json`) |
| **Topology target generator + loss** — extend `targets.py` with `build_road_topology_targets(samples)` rasterizing road-region masks + heading from `Lanes_Ordinary.json` / `Lanes_Temporary.json` centerlines; edge supervision from `Relations.json`. Loss: dice + masked-BCE on the affinity channel; cosine loss on heading; binary edge-classification loss for connectivity. | ✅ | Synthetic Y-junction GT produces a target with the expected branching topology; loss decreases on a 3-iter overfit test | `loaders.hd_map` (`_derive_lane_topology_relations`), `training.losses` (`masked_heading_cosine_loss`) |
| **Per-edge precision / recall metric** — `evaluate.py` adds `topology_edge_pr_re_f1` matching predicted edges to GT edges by endpoint distance + relation_type equality. | ✅ | Synthetic test: 5 GT edges + 5 close predictions → F1 = 1.0; 5 GT + 5 random → F1 ≈ 0; metric reported per epoch in `validate()` | `core.geometry`, `training.metrics`, `training.evaluate` |
| **Document the weak baseline** — explicit note in `docs/baselines/phase_0.md` that road topology is expected to underperform; record the achieved edge F1 as the floor that Phase 3's backbone-fine-tuning experiments (extended BEV channels) should beat. | 🟡 | Section in baseline doc names the metric, the achieved value, and the rationale (BEV-only inputs lack road-network priors) — skeleton landed, numbers pending the actual training run | None |

> **Phase 0 deviation from spec**: the README originally called for a learnable "binary
> edge-classification loss for connectivity". The landed implementation derives edges
> deterministically at inference time from centerline endpoint pairing (proximity + heading
> alignment) and supervises only the affinity + heading channels. A learnable edge head can be
> added in a Phase 0.x follow-up if the deterministic pairing's recall proves insufficient.

### Phase 1 — Query-based fusion + per-head cross-modal heads (ground branch's slice)

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Refactor `GroundBranch` to expose backbone features** (no heads attached) — heads move to the top-level [`src/heads/`](../../heads/README.md) package (cross-modal); ground branch becomes a pure feature extractor consumed by query fusion. | ✅ | `GroundBranch.forward_features(sample) -> Tensor` is wired; `Branch.modality = "ground"` packages features as `{"ground": tensor}` for `QueryHead` dispatch; the runner is feature-centric and reads heads from the top-level `pipeline.yaml > heads:`. Loss lives per-head on `QueryHead.compute_loss(features_per_branch, samples)`; the trainer's `compute_batch_losses` is feature-centric. | `branches/README.md` Phase 1 (branch / head decoupling); `fusion/README.md` Phase 1 |
| **Per-class fine-tune flow on head-local classifier weights** — the `freeze_all_except_class` API operates on each head's `self.classifier: PerClassClassifier` ([src/heads/_classifier.py](../../heads/_classifier.py)), independent of the shared geometry decoder. | ✅ | `MarkingLineHead` / `MarkingPolygonHead` populate `self.classifier` from their `classes` list; `QueryHead.freeze_all_except_class` calls `PerClassClassifier.freeze_all_except(class_name)`; only that class's `nn.Linear` stays trainable. | `branches/README.md`, `training.head_finetuner` |
| **Replace dense-mask BEV concretes with query-based heads** — single `QueryHead` per element type predicting (presence, geometry, per-class binary logits) per query. | ✅ | The four heads (`head:curb`, `head:marking_line`, `head:marking_polygon`, `head:road_topology`) all subclass one of the three `_QueryHeadScaffold` derivatives in [src/heads/_bev_bases.py](../../heads/_bev_bases.py). | `branches/README.md` |

### Phase 3 — Vector outputs (ground branch's slice)

> **Prerequisite**: the canonical map-schema superset (`export/README.md` Phase 3 task 1-3 — survey HD-map standards via web search → build superset → schema-keeper-driven delta on `MapElement` / `ElementType`) must merge **before** the vector-decoder work below starts. The decoders need to emit superset-compliant outputs, not retro-fitted ones.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Replace `elements_from_mask` MVP with skeletonize → polyline-trace** — current implementation emits 2-vertex polylines from connected-component bounding boxes. Use morphological skeletonization (e.g. `skimage.morphology.skeletonize`) → graph traversal → ordered polyline. | ⬜ | Synthetic curved-line mask produces a polyline that follows the curve to within 1 px / vertex; `tests/branches/test_head_base.py::test_elements_from_mask_horizontal_stripe_emits_polyline` still passes | `export/README.md` Phase 3 (superset locked in) |
| **Curve-aware polyline simplification** — Douglas–Peucker (`shapely`) to reduce vertex count after tracing; configurable `epsilon_m` per kind. | ⬜ | Round-trip a synthetic 100-pixel polyline; vertex count after simplification < 10 with `epsilon_m=0.05` | None |
| **Polygon contour extraction** — for `MARKING_POLYGON` heads, replace bbox-rectangle output with `cv2.findContours` / `skimage.measure.find_contours`. Emit ordered polygon vertices, simplified via Douglas–Peucker. | ⬜ | Synthetic curved-polygon mask produces a closed polygon that approximates the contour to within 1 px / vertex | None |
| **Re-train + verify no regression vs Phase 0** — same training schedule with vector outputs enabled; per-class F1 ≥ Phase 0 baseline. | ⬜ | `docs/baselines/phase_3.md` shows per-class F1 ≥ Phase 0 within noise | `training` (validate metrics) |

### Phase 3 — Backbone fine-tuning experiments — extended BEV channels (ground-branch consumer side)

Part of Phase 3's backbone-experiments thread (THMA-style MAE + encoder swaps + BEV channel enrichment). Production-data metrics from West Bay drive which experiments help.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Widen `SegFormerBackbone` first conv** — accept arbitrary `in_channels`. Default 3 (current behavior) preserved; 7 supported (intensity, max-z, min-z, OSM road, OSM heading, traj density, traj heading). | ⬜ | Forward `(B, 7, 1024, 1024)` → `(B, 256, 1024, 1024)`; pretrained-weight loading handles channel mismatch by averaging RGB filter across input channels | None (within ground branch) |
| **Wire BEV channels into `data.transforms.bev_project`** — accept additional channel sources from the dataset adapter; output shape becomes `(H, W, C)` with `C` from config. | ⬜ | `bev_image` shape matches the configured channel count; tests cover both the 3-channel default and the 7-channel extended path | `loaders.osm_channel`, `loaders.trajectory_density_channel`, `data.sample` (channel count not hardcoded) |
| **Per-channel target rasterization** — current `targets.py` is single-class-per-pixel; verify it still works with multi-channel BEV (it doesn't read the BEV image, only writes target masks, so should be a no-op). | ⬜ | `tests/branches/test_targets.py` passes unchanged | None |
| **Channel-ablation training runs** — 4 runs: `(intensity+heights only)`, `(+ OSM)`, `(+ trajectory)`, `(+ both)`. Same training schedule, same val split. | ⬜ | All 4 runs converge; metrics tabulated in `docs/baselines/phase_3.md` | Channels above |
| **Document per-channel F1 delta** — which classes improve most from OSM (lane lines? curbs?), which from trajectory? | ⬜ | `docs/baselines/phase_3.md` has per-class delta table; informative even if some channels don't help | None |
| **Re-evaluate `road_topology` against the Phase 0 weak baseline** — same head, same loss, retrained with 7-channel BEV. OSM gives the actual road graph; trajectory density gives observed driving lanes. Topology edge precision/recall is the most channel-sensitive metric; this is the cleanest signal that the new channels do something. | ⬜ | Edge F1 (OSM-on vs OSM-off) ≥ 2× the Phase 0 floor — or, if not, a documented finding (e.g. OSM coverage gaps in the Hamburg val region) | `loaders.osm_channel`, `loaders.trajectory_density_channel` |
| **Per-channel ablation specifically for `road_topology`** — because topology is the hypothesis-test for the new channels, ablate it separately: `(BEV only)` vs `(+ OSM)` vs `(+ trajectory)` vs `(+ both)`. Other heads' ablation runs share the same checkpoints but the topology numbers get their own table. | ⬜ | `docs/baselines/phase_3.md` has a dedicated road-topology ablation table; OSM contribution and trajectory contribution are individually attributable | None |

## What's wired today

See the [What's wired today](#whats-wired-today) section above — that block is the canonical one.
