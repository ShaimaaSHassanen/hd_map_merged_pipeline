# Segmentation Fallback Plan — Single Unified-Class SegFormer Per Modality

## When to pull this trigger

Use this plan **only if** the current MapTR-class architecture (Phase A multi-layer DAB + Phase B perm-equivariant loss + DN training + anchor-offset fix) still produces ego-centered scribbles after **15k training steps with no descent in `train/loss/total`**. If loss is descending and `max_ext` (per-sample geometry extent in the visualizer) crosses the 5 m mark, the query-based path is working — keep going.

This plan exists as an explicit escape hatch with these constraints:

1. **Time-to-baseline matters more than SOTA** — get any non-degenerate output in days, not weeks.
2. **Reverting to query-based must be one config flip** — not a code rollback. The query-based heads stay registered and usable; the unified-seg head lands alongside as an alternative.
3. **Shared infrastructure is preserved** — `MapElement`, fusion, confidence routing, exporters, runs/ layout, manifest, active-learning loop, training pipeline all stay identical. Only the per-modality model changes.

## Architectural overview — one model, one checkpoint

The Branch/Head split was infrastructure for the **multi-head case** (different heads sharing one backbone). For unified-seg there's exactly one consumer of the encoder, so the split adds no value. We collapse to a single `nn.Module` that bundles the entire ground pipeline:

```
src/heads/
├── _bev_bases.py             ← QueryHead (existing, untouched)
├── unified_seg.py            ← @register_head("head:bev_unified_seg") (NEW)
├── _seg_postprocess.py       ← skeletonize + contour helpers (NEW)
├── curb.py / marking_line.py / ...   ← query-based variants (existing)
```

The unified head **owns the entire SegFormer** (encoder + lightweight MLP decoder + final 1×1 conv mapped to all classes). HuggingFace's `SegformerForSemanticSegmentation` provides the exact wrapper. **One nn.Module, one state_dict, one .pt file** (~5M params for MiT-B0, ~25M for MiT-B2).

When this head is enabled in `configs/branches/ground.yaml`'s `enabled_heads`, the trainer's component iterator sees only this one head. `backbones/ground_2_5d.pt` is not written; `decoders/polyline.pt` is not written; per-head `.pt` files are not written. **Just `heads/bev_unified_seg.pt`.**

## On-disk layout comparison

| `enabled_heads` setting | Files in `runs/<phase>/<run>/checkpoints/` |
|---|---|
| `[head:curb, head:marking_line, head:marking_polygon, head:road_topology]` (current MapTR-class) | `backbones/ground_2_5d.pt` + 4 × `heads/<name>.pt` + 2 × `decoders/<kind>.pt` = **7 files** |
| `[head:bev_unified_seg]` (this fallback) | `heads/bev_unified_seg.pt` = **1 file** |

## The unified head

```python
@register_head("head:bev_unified_seg")
class UnifiedSegHead(Head):
    """End-to-end ground model: SegFormer (encoder + decoder + final conv) + per-class
    deterministic post-processing → MapElements. One nn.Module, one .pt file.
    """

    classes = [
        # Polyline kinds (post-process via skeletonize → polyline)
        "curb_high", "curb_low",
        "solid", "dashed", "stop_line",
        "lane",                    # → topology relations via _pair_endpoints
        # Polygon kinds (post-process via findContours → polygon)
        "pedestrian_crossing", "chevron",
        "arrow_left", "arrow_straight", "arrow_right",
        "arrow_straight_left", "arrow_straight_right",
        "arrow_deflection_left", "arrow_deflection_right", "arrow_left_right",
        "bicycle_crossing",
    ]

    def __init__(self, backbone_variant: str = "MiT-B0"):
        from transformers import SegformerForSemanticSegmentation
        super().__init__()
        self.model = SegformerForSemanticSegmentation.from_pretrained(
            f"nvidia/mit-{backbone_variant.lower().replace('mit-', '')}",
            num_labels=len(self.classes),
            ignore_mismatched_sizes=True,
        )

    def compute_loss(self, features_per_branch, samples):
        bev = self._stack_bev(samples)                              # (B, 3, H, W)
        logits = self.model(pixel_values=bev).logits                # (B, num_classes, H, W)
        targets = self._rasterize_multiclass_gt(samples)            # (B, num_classes, H, W) one-hot
        return focal_loss(logits, targets) + dice_loss(logits, targets)

    def forward_inference(self, features_per_branch, sample):
        bev = self._stack_bev([sample])
        masks = self.model(pixel_values=bev).logits.sigmoid()[0]    # (num_classes, H, W)
        return self._extract_elements_per_class(masks.cpu().numpy(), sample)
```

Each class's mask is post-processed differently:
- **Polyline kinds** (curb, lane markings, lane centerlines): `skimage.morphology.skeletonize` → connected-component label → ordered pixel walk → `shapely.LineString.simplify(0.5)`.
- **Polygon kinds**: `cv2.findContours` (RETR_EXTERNAL + CHAIN_APPROX_TC89_L1) → `shapely.Polygon.simplify(0.3)`.
- **Lane topology relations**: derived post-hoc from the `lane` polylines via the existing `_pair_endpoints` logic in `road_topology.py` (endpoint proximity + heading alignment).

All post-processing is **deterministic** — no learned weights, just classical CV ops.

## Loss & training

```python
focal_loss   = F.binary_cross_entropy_with_logits(logits, targets, reduction="none") * focal_modulator
dice_loss    = 1 - (2 * (logits.sigmoid() * targets).sum() / (logits.sigmoid().sum() + targets.sum() + eps))
total = focal_loss.mean() + 0.5 * dice_loss
```

**Per-class weights**: optional `class_weights` dict in the YAML; multiplies each class's focal contribution. Easy to up-weight rare classes (`arrow_left_right`).

**No Hungarian, no permutation-equivariant loss, no DN training, no LR warmup pathology.** Standard segmentation recipe.

**GT rasterization** (new helper `_rasterize_multiclass_gt`):
1. For each sample, init a `(num_classes, H, W)` zero tensor.
2. For each GT element, project UTM → VRF → BEV pixel via the new public `loaders.bev_image.vrf_to_pixel` helper.
3. Polylines: `cv2.polylines(mask[class_idx], pixel_polyline, color=1, thickness=2)`.
4. Polygons: `cv2.fillPoly(mask[class_idx], pixel_polygon_vertices, color=1)`.
5. Stack into batch.

## Migration & backward-compat

**To switch to unified-seg**:

```yaml
# configs/branches/ground.yaml
enabled_heads:
  - head:bev_unified_seg     # was [head:curb, head:marking_line, ...]
```

```bash
python scripts/train.py --branch ground --phase phase_seg --no-resume
```

That's it. New checkpoints land under `logs/phase_seg/<run>/checkpoints/heads/bev_unified_seg.pt`, separate from the query-based phase folders. Both architectures coexist on disk.

**To switch back**:

```yaml
enabled_heads:
  - head:curb
  - head:marking_line
  - head:marking_polygon
  - head:road_topology
```

Same one-line config change, opposite direction. **Zero code changes between the two paths.**

**Inference**: `scripts/run_inference.py` reads `enabled_heads` from `pipeline.yaml` (mirrors `branches/ground.yaml`) — flip both atomically.

## Phase 3 future-compat

When aerial + camera branches land, the Branch abstraction re-earns its keep for cross-modal heads. Unified-seg stays single-modality:

| Future state | Files |
|---|---|
| Phase 3 with both unified-seg + cross-modal heads | `heads/bev_unified_seg.pt` (ground only) + `backbones/aerial_3d.pt` + `backbones/camera.pt` + `heads/<cross-modal>.pt` for each |
| Phase 3 with unified-seg per modality only | 3 unified files: `heads/bev_unified_seg.pt`, `heads/aerial_unified_seg.pt`, `heads/camera_unified_seg.pt` |

Both are clean. No cross-modal weight sharing in the unified-seg paradigm — that's the trade-off for "ONE checkpoint."

## Tradeoffs

### Pros
- **Stable training** — segmentation losses are decades-mature; no DETR convergence pathology.
- **Dense supervision** — every BEV pixel contributes; F1 typically materializes within 5-10 epochs.
- **One file**, one model, simple deployment.
- **Multi-task synergy** — shared encoder + decoder learns features useful for every class.
- **Visualizable mid-training** — dump the predicted mask to PNG; you SEE if learning is happening from epoch 1.
- **Proven at scale** — THMA labels 30k km/day with a near-identical architecture.
- **Per-pixel resolution** — 5cm at current 0.05 m/px BEV.
- **Branch backbone forward is skipped** — `UnifiedSegHead.requires_branch_features = False` lets the trainer (`_features_per_branch_batch`) and runner (`_dispatch_feature_centric`) short-circuit `GroundBranch.forward_features(_batch)` whenever every enabled head is self-contained. The ground-branch backbone forward dominates per-step compute, so for a unified-seg-only configuration this roughly halves per-step time on top of the single-checkpoint, single-model deployment win — the dominant speed advantage of this fallback over the query-based path.

### Cons
- **Post-processing artifacts**: skeletonization branch points (T-intersections become forks); contour noise on curved polygons.
- **Touching instances merge**: two parallel solid lines 10cm apart skeletonize as one zigzag. Mitigation: per-class confidence threshold + minimum-length filter.
- **No native per-element confidence** — must average per-pixel mask probability along the polyline. Less calibrated than DETR's per-query confidence.
- **Per-class fine-tuning is harder**: shared decoder weights mean "fine-tune just `solid`" requires either freezing all-but-one channel of the final 1×1 conv or replicating that conv per class. Workable but more code.
- **Pixel-quantized output** — sub-pixel accuracy is hard. Query-based DETR can output sub-pixel coords natively.
- **Lane topology may be flaky** — extracting endpoint-connected polylines from masks is brittle. Likely needs a separate "lane direction" channel in the multi-class output, or accept noisier topology relations.

## Risks specific to our project

1. **3DHD label rasterization is lossy**. GT polylines have sub-pixel precision; rasterizing to a 1024×1024 mask loses that. Validation against vector GT becomes "compare unrasterized GT vs vectorized predictions" — two layers of conversion.
2. **Lane topology** is the weakest link. Mitigation: separate "lane direction" channel + endpoint-pair extraction. Topology F1 may stay low even with this — already true today.
3. **Per-class active-learning loop** doesn't naturally apply to a multi-class decoder. Workaround: save per-class slices of the final 1×1 conv as `heads/bev_unified_seg/<class>.pt`, load independently. ~50 lines of additional checkpoint plumbing.

## Effort estimate

| Component | Days |
|---|---|
| `UnifiedSegHead` class + HuggingFace SegFormer wiring | 1 |
| Multi-class GT rasterization (`_rasterize_multiclass_gt`) | 1 |
| Post-processing module (`_seg_postprocess.py`: skeletonize + contour + simplify) | 2 |
| Focal + Dice loss helpers (or reuse `torch.nn.BCEWithLogitsLoss` + custom Dice) | 0.5 |
| Lane direction map + topology relation extraction | 1.5 |
| Config (`configs/heads/bev_unified_seg.yaml`) | 0.25 |
| Tests (rasterization round-trip, post-process correctness, head smoke) | 1.5 |
| Triad sweep + docs | 1 |
| **Total** | **~7 days** |

Smaller than the MapTR-class architecture work (~12-15 days completed) — partly because we reuse existing infrastructure, partly because segmentation is mature and the unified shape avoids per-head boilerplate.

## Decision matrix

| Symptom | Action |
|---|---|
| `train/loss/total` descending monotonically + F1 > 0.05 by 5k steps | Stay query-based. Keep training. |
| Loss descending but F1 = 0 by 15k steps | Diagnose head specifically (presence threshold? class loss dominating?). Don't pull fallback yet. |
| Loss oscillating after warmup OR `max_ext < 1m` after 5k steps | The anchor-offset fix should resolve this. If it doesn't, **pull this fallback**. |
| Need a baseline number for a deadline | Pull this fallback. Faster. |
| Pursuing SOTA / vectorized HD map publication | Stay query-based. MapTR family is the way. |

## What this plan does NOT touch

- `MapElement` schema, `ElementType` enum
- Fusion (`src/fusion/`)
- Confidence routing
- Exporters (Lanelet2, NDS)
- Active-learning loop / review queue
- Datasets + loaders (other than promoting `vrf_to_pixel` from the visualizer into `loaders/bev_image.py` as a public helper)
- Branches (`GroundBranch` stays registered; just bypassed when unified-seg is the only enabled head)
- Runs/ layout + manifest
- DN training infrastructure (stays in place but unused)
- Visualizer (works on any `MapElement` regardless of head type)

The scope is **strictly per-head replacement plus one shared rasterization helper**. If the unified-seg path works, you keep all the surrounding infrastructure investment. If it doesn't, you delete the new files and the original architecture is bit-for-bit unchanged.

## Implementation stages (for incremental delivery)

- **Stage 1**: scaffold — head class + post-processing module + GT rasterization stub + config + smoke test. Code compiles and head registers; not yet trainable end-to-end.
- **Stage 2**: full GT rasterization + actual loss + lane direction map + topology relations.
- **Stage 3**: tests (rasterization round-trip, post-processing correctness, end-to-end smoke) + post-feature triad.
- **Stage 4 (deferred)**: per-class fine-tuning support (slice the final 1×1 conv).
