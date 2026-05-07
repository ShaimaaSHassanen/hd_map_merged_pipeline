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

**Key invariant** (the [_classifier.py](../../heads/_classifier.py) `PerClassClassifier`): each per-class head is its own `nn.Conv2d(C, 1, 1)`. Independent weights; **no softmax coupling**. Adding a new class registers a new sub-module + fine-tunes only its weights. Detector and existing class classifiers stay frozen.

## Heads

PR-3b migrated all six heads to the top-level [`src/heads/`](../../heads/README.md) package as `QueryHead` subclasses, and PR-3c deleted the legacy `branches/ground/heads/` directory + the `ground_2_5d:<head_name>` legacy keys. The table below lists the **registry keys** the heads are served from — `src/heads/` is the only home today.

| Registry key | File | Element type | What it emits / does |
|---|---|---|---|
| `head:curb` | [src/heads/curbs.py](../../heads/curbs.py) | `CURB` | Single binary detector over `Curbs.json` (high + low). |
| `head:marking_line:detector` | [src/heads/marking_line.py](../../heads/marking_line.py) | `MARKING_LINE` | Binary mask: "any line-shaped marking pixel". Gates the classifier's loss. |
| `head:marking_line:classifier` | [src/heads/marking_line.py](../../heads/marking_line.py) | `MARKING_LINE` (with `attributes.kind`) | Per-class: `solid`, `dashed`, `stop_line`. |
| `head:marking_polygon:detector` | [src/heads/marking_polygon.py](../../heads/marking_polygon.py) | `MARKING_POLYGON` | Binary mask: "any polygon-shaped marking pixel". |
| `head:marking_polygon:classifier` | [src/heads/marking_polygon.py](../../heads/marking_polygon.py) | `MARKING_POLYGON` (with `attributes.kind`) | Per-class: `pedestrian_crossing`, `chevron`, 8 arrow types. |
| `head:road_topology` | [src/heads/road_topology.py](../../heads/road_topology.py) | `RELATION` (lane successor / merge / split edges); also `LANE` centerlines as a side-output | Predicts road-region affinity + per-pixel heading from BEV; post-processes to lane centerlines + connectivity. **Acknowledged-weak baseline** — BEV alone can't reliably recover topology. Phase 3's OSM + trajectory channels are expected to lift this substantially. |

`GroundBranch.__init__` accepts an `enabled_heads: list[str] | None` of top-level head registry keys (`head:<element_type>:<class>`); each is resolved via `registry.get_head` and instantiated into `self.heads[head.name]`. The runner usage path passes `enabled_heads=None` (heads live at top level under `configs/pipeline.yaml > heads:`); the trainer path lists the keys explicitly under `configs/branches/ground.yaml > enabled_heads:`, and per-head constructor kwargs / loss weights live in `configs/heads/<key_with_colons_as_underscores>.yaml`. The `_LEGACY_HEAD_NAME_TO_NEW_KEY` translation table is gone (PR-3c).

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
| `enabled_heads` | `None` (runner) / explicit registry-key list (trainer) | When non-empty, each entry is a top-level registry key (`head:<element_type>:<class>`) instantiated into `self.heads`. The runner passes `None` because heads live at top level under `configs/pipeline.yaml > heads:`. (Post-PR-4 the trainer path no longer goes through `GroundBranch.__init__` for head construction — `scripts/train_ground.py` instantiates heads directly from each `configs/heads/<head>.yaml` and registers them on the trainer's `top_level_components`.) |
| `head_kwargs` | `{}` | `dict[head_key, dict]` — per-head constructor kwargs (e.g. `head:marking_line:classifier: {classes: [solid, dashed, stop_line]}`). Trainer path now reads these from `configs/heads/<head>.yaml > kwargs:` instead. |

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

### Detectors

Each detector is a small MLP/conv head on the SegFormer feature pyramid producing a single-channel logit map at full resolution. Loss: `Dice + BCE`.

### Per-class classifiers

Each classifier is a `PerClassClassifier` ([heads/_classifier.py](heads/_classifier.py)) with one `Conv2d(C, 1, 1)` per class. Independent weights. Loss: per-class focal-BCE, **masked to detector-positive pixels** so unrelated background pixels don't flood the gradient.

### Inference flow

1. `forward_features(sample)` — backbone → SegFormer-decoded `(B, C, S, S)` feature tensor (after the BEV center-crop to `bev_crop_size_px`). The inherited `Branch.forward()` calls this once and dispatches the tensor to each registered head's `forward_inference(features, sample)`.
2. Detector → binary mask → connected components = candidate instances.
3. Per-instance, run all per-class classifiers; per-class score = mean over instance pixels.
4. Argmax (with per-class threshold) assigns the instance's `kind`.
5. Rasterize instance back to polyline (line) / polygon (polygon), back-project to UTM via `Sample.sample_pose`, emit `MapElement`.

### Adding a new ground-marking class

```bash
# 1. Add the class to the appropriate classifier's `classes` list under
#    configs/heads/marking_line_classifier.yaml > kwargs.classes (or
#    configs/heads/marking_polygon_classifier.yaml).
# 2. Add a per-class threshold to configs/pipeline.yaml > confidence.thresholds.
# 3. (If needed) add a kind mapping to the dataset's taxonomy under loaders/taxonomies/.
# 4. Fine-tune only the new class's classifier weights:
python scripts/train_head.py --config configs/training/finetune_head.yaml \
    branch=ground_2_5d head=head:marking_line:classifier \
    head.new_class=double_solid
```

The detector and existing classifiers stay frozen; only the new class's `Conv2d` learns. See [_classifier.py::PerClassClassifier.freeze_all_except](../../heads/_classifier.py).

## What's wired today

- [backbone.py](backbone.py) — `SegFormerBackbone` over HuggingFace `transformers.SegformerModel` (MiT-B0…B5, ImageNet-pretrained by default) + all-MLP decoder. Always-on gradient checkpointing on the inner encoder (try `gradient_checkpointing_enable()`, fall back to the `SegformerEncoder.gradient_checkpointing` flag). Returns `(B, decoder_channels, H, W)` at input resolution.
- [targets.py](targets.py) — UTM → VRF → BEV-pixel rasterizer. `build_targets_batch(samples, line_classes, poly_classes, image_size=...)` and `build_road_topology_targets_batch(samples, image_size=...)` return per-head / per-class binary masks the trainer feeds into the losses. `image_size` (defaulting to `BEV_SIZE_PX = 1024`) flows through to the inner `_add_polyline` / `_add_polygon` rasterizers and the inner `utm_to_bev_pixels`, with `half_extent_m` derived as `image_size * BEV_RESOLUTION_M / 2` so cropped BEVs target the cropped FOV rather than the canonical 1024 one. Frame matches `data/transforms/bev_project.project_to_bev`.
- The 6 ground-attending heads + their shared helpers (`_classifier.py`, `_bev_utils.py`, `_bev_bases.py`) live canonically in the top-level [`src/heads/`](../../heads/README.md) package — see the heads README for the per-head registry-key table. PR-3c (landed) deleted the legacy `branches/ground/heads/` directory; nothing under `branches/ground/` provides head code today.
- [branch.py](branch.py) — `forward_features(sample)` returns the SegFormer-decoded `(1, C, S, S)` tensor for one sample (BEV → tensor → center-crop → backbone). `forward_features_batch(samples)` is the batched equivalent returning `(B, C, S, S)`. The pipeline runner (feature-centric dispatch) consumes those directly. The inherited `Branch.forward()` is a transitional shim used by `BranchTrainer.validate` until PR-5 retires it. `forward_batch(bev)` is a legacy raw-logit batched path used by `compute_loss_batch`; PR-4 retires it. `compute_loss_batch(samples)` rasterizes targets and returns `{head_name: scalar_tensor}` ready for `loss.backward()`; `compute_loss(sample)` delegates to it. All forward paths center-crop the loaded BEV to `bev_crop_size_px` (no-op when it equals 1024) via the private `_center_crop_bev` helper.
- `transformers` is in [environment.yml](../../../environment.yml).
- Smoke tests under `tests/branches/` exercise the backbone forward, per-class classifier independence, a single supervised step that reduces loss, and the road_topology head's gradient flow + non-empty-RELATION-list invariant.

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
| **Document the weak baseline** — explicit note in `docs/baselines/phase_0.md` that road topology is expected to underperform; record the achieved edge F1 as the floor that Phase 3 should beat. | 🟡 | Section in baseline doc names the metric, the achieved value, and the rationale (BEV-only inputs lack road-network priors) — skeleton landed, numbers pending the actual training run | None |

> **Phase 0 deviation from spec**: the README originally called for a learnable "binary
> edge-classification loss for connectivity". The landed implementation derives edges
> deterministically at inference time from centerline endpoint pairing (proximity + heading
> alignment) and supervises only the affinity + heading channels. A learnable edge head can be
> added in a Phase 0.x follow-up if the deterministic pairing's recall proves insufficient.

### Phase 1 — Query-based fusion + per-head cross-modal heads (ground branch's slice)

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Refactor `GroundBranch` to expose backbone features** (no heads attached) — heads move to the top-level [`src/heads/`](../../heads/README.md) package (cross-modal); ground branch becomes a pure feature extractor consumed by query fusion. | 🟡 | `GroundBranch.forward_features(sample) -> Tensor` is wired (PR-2). PR-3b landed `Branch.modality = "ground"` so the runner packages features as `{"ground": tensor}` for `QueryHead` dispatch. PR-3c (landed) made the runner do the dispatch directly (heads at top level under `pipeline.yaml > heads:`); the legacy `forward_batch` / `compute_loss_batch` raw-logit paths still exist for the trainer — PR-4 retires them in favour of per-head `compute_loss(features_per_branch, sample)` dispatch. | `branches/README.md` Phase 1 (branch / head decoupling); `fusion/README.md` Phase 1 |
| **Migrate per-class fine-tune flow to query-based** — the `freeze_all_except_class` API stays, but it now operates on the cross-modal head's per-class query weights, not the ground-branch's `PerClassClassifier`. | 🟡 | PR-3b's `BEVPerClassClassifierQueryHead` exposes `self.classifier: PerClassClassifier` so `QueryHead.freeze_all_except_class` works out-of-the-box on the migrated `marking_line_classifier` / `marking_polygon_classifier` heads. Acceptance ✅ once the learnable per-class query weights replace the BEV classifier. | `branches/README.md`, `training.head_finetuner` |
| **Drop the `BinaryDetectorHead` / `PerClassClassifierHead` BEV concretes** — replaced by `QueryHead` in the top-level [`src/heads/`](../../heads/README.md) package. | ✅ | PR-3b (landed) added the `QueryHead`-derived equivalents in [src/heads/_bev_bases.py](../../heads/_bev_bases.py) and migrated the five concrete heads. PR-3c (landed) deleted `branches/ground/heads/` outright along with the `_LEGACY_HEAD_NAME_TO_NEW_KEY` translation table on `GroundBranch`. | `branches/README.md` |

### Phase 2 — Vector outputs (ground branch's slice)

> **Prerequisite**: the canonical map-schema superset (`export/README.md` Phase 2 task 1-3 — survey HD-map standards via web search → build superset → schema-keeper-driven delta on `MapElement` / `ElementType`) must merge **before** the vector-decoder work below starts. The decoders need to emit superset-compliant outputs, not retro-fitted ones.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Replace `elements_from_mask` MVP with skeletonize → polyline-trace** — current implementation emits 2-vertex polylines from connected-component bounding boxes. Use morphological skeletonization (e.g. `skimage.morphology.skeletonize`) → graph traversal → ordered polyline. | ⬜ | Synthetic curved-line mask produces a polyline that follows the curve to within 1 px / vertex; `tests/branches/test_head_base.py::test_elements_from_mask_horizontal_stripe_emits_polyline` still passes | `export/README.md` Phase 2 (superset locked in) |
| **Curve-aware polyline simplification** — Douglas–Peucker (`shapely`) to reduce vertex count after tracing; configurable `epsilon_m` per kind. | ⬜ | Round-trip a synthetic 100-pixel polyline; vertex count after simplification < 10 with `epsilon_m=0.05` | None |
| **Polygon contour extraction** — for `MARKING_POLYGON` heads, replace bbox-rectangle output with `cv2.findContours` / `skimage.measure.find_contours`. Emit ordered polygon vertices, simplified via Douglas–Peucker. | ⬜ | Synthetic curved-polygon mask produces a closed polygon that approximates the contour to within 1 px / vertex | None |
| **Re-train + verify no regression vs Phase 0** — same training schedule with vector outputs enabled; per-class F1 ≥ Phase 0 baseline. | ⬜ | `docs/baselines/phase_1.md` shows per-class F1 ≥ Phase 0 within noise | `training` (validate metrics) |

### Phase 3 — 3DHD with extended BEV channels (ground-branch consumer side)

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Widen `SegFormerBackbone` first conv** — accept arbitrary `in_channels`. Default 3 (current behavior) preserved; 7 supported (intensity, max-z, min-z, OSM road, OSM heading, traj density, traj heading). | ⬜ | Forward `(B, 7, 1024, 1024)` → `(B, 256, 1024, 1024)`; pretrained-weight loading handles channel mismatch by averaging RGB filter across input channels | None (within ground branch) |
| **Wire BEV channels into `data.transforms.bev_project`** — accept additional channel sources from the dataset adapter; output shape becomes `(H, W, C)` with `C` from config. | ⬜ | `bev_image` shape matches the configured channel count; tests cover both 3-channel (legacy) and 7-channel paths | `loaders.osm_channel`, `loaders.trajectory_density_channel`, `data.sample` (channel count not hardcoded) |
| **Per-channel target rasterization** — current `targets.py` is single-class-per-pixel; verify it still works with multi-channel BEV (it doesn't read the BEV image, only writes target masks, so should be a no-op). | ⬜ | `tests/branches/test_targets.py` passes unchanged | None |
| **Channel-ablation training runs** — 4 runs: `(intensity+heights only)`, `(+ OSM)`, `(+ trajectory)`, `(+ both)`. Same training schedule, same val split. | ⬜ | All 4 runs converge; metrics tabulated in `docs/baselines/phase_2.md` | Channels above |
| **Document per-channel F1 delta** — which classes improve most from OSM (lane lines? curbs?), which from trajectory? | ⬜ | `docs/baselines/phase_2.md` has per-class delta table; informative even if some channels don't help | None |
| **Re-evaluate `road_topology` against the Phase 0 weak baseline** — same head, same loss, retrained with 7-channel BEV. OSM gives the actual road graph; trajectory density gives observed driving lanes. Topology edge precision/recall is the most channel-sensitive metric; this is the cleanest signal that the new channels do something. | ⬜ | Edge F1 (OSM-on vs OSM-off) ≥ 2× the Phase 0 floor — or, if not, a documented finding (e.g. OSM coverage gaps in the Hamburg val region) | `loaders.osm_channel`, `loaders.trajectory_density_channel` |
| **Per-channel ablation specifically for `road_topology`** — because topology is the hypothesis-test for the new channels, ablate it separately: `(BEV only)` vs `(+ OSM)` vs `(+ trajectory)` vs `(+ both)`. Other heads' ablation runs share the same checkpoints but the topology numbers get their own table. | ⬜ | `docs/baselines/phase_2.md` has a dedicated road-topology ablation table; OSM contribution and trajectory contribution are individually attributable | None |

## What's wired today

See the section of the same name above. (Previously this README duplicated the entry; the
earlier block is the canonical one post-PR-3c.)
