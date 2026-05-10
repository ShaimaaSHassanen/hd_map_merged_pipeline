# `heads/` — top-level cross-modal head package

Heads live here (sibling to [src/branches/](../branches/README.md) and [src/decoders/](../decoders/)), not under any specific branch, because they are conceptually modality-agnostic: a `MarkingLineHead` can declare `attend_to=["ground", "camera"]` and consume features from both branches without either branch knowing about the head. See [src/branches/README.md](../branches/README.md) for the `QueryHead` ABC and the multi-modal-shaped dispatch contract (`features_per_branch: dict[str, Tensor]`).

This package's location (sibling to `branches/`, not nested under it) is dictated by [.claude/CLAUDE.md](../../.claude/CLAUDE.md) rule 5: heads must not import across branches. A `branches/heads/` location would either re-introduce that coupling or require ad-hoc `sys.path` gymnastics.

## Head shape

Every concrete head is a `QueryHead` subclass with the following building blocks (see [_bev_bases.py](_bev_bases.py)):

1. **DAB-style queries** — split into a per-query learnable 2D anchor `anchor_xy: nn.Parameter(N, 2)` in normalized BEV space (grid-initialized over `[-0.9, 0.9]` so queries start spatially diverse from step 0) plus a learnable content embedding `content_query: nn.Parameter(N, D)`. The anchor passes through `pos_query_mlp(sin_pos_embedding_anchor_xy(anchor_xy, D))` to produce the positional query consumed by the decoder layers (DAB-DETR eq. 1-2).
2. **Per-modality input projections** — `nn.Linear` per modality in `attend_to` maps each backbone's channel count onto the head's shared `d_model`. Projected tokens get 2D sinusoidal positional encoding before cross-attention.
3. **Multi-layer transformer decoder** — `nn.ModuleList[DecoderLayer]` of length `num_decoder_layers` (default `3`). Each [`DecoderLayer`](../fusion/decoder_layer.py) runs self-attention → cross-attention → FFN with residual + LayerNorm; queries carry `query_pos` through both attention sub-layers (DAB formulation `Q = K = C + P, V = C`).
4. **Geometry decoder** ([decoders.QueryGeometryDecoder](../decoders/_query_geometry.py)) — supplied at head construction time, NOT owned by the head (held via `_decoder` non-submodule reference so its parameters check-point under `decoders/<name>.pt`, not under the head). Maps each decoded query token to `{"presence": (B, N), "geometry": (B, N, num_points, 3)}`.
5. **Optional per-class classifier** ([_classifier.py](_classifier.py) `PerClassClassifier`) — head-local. With-classes variants own one `nn.Linear(d_model, 1)` per class; independent classifiers, no softmax coupling. Owned by the head (not the decoder) so the active-learning fine-tuning loop can update a single class's weights without touching the shared decoder.

**Loss path** — query predictions match GT elements via Hungarian assignment ([fusion.hungarian_match_batch](../fusion/hungarian.py)) using a permutation-equivariant L1 cost (forward/reverse for polylines; cyclic-rotation × reflection for polygons — selected by `geometry_kind`). Matched queries are supervised with [training.losses_set.set_prediction_loss](../training/losses_set.py) (presence BCE + perm-equivariant geometry L1 + cosine edge-direction loss against the L1-best-aligned GT + per-class BCE). The same `geometry_kind` threads through the matcher and the loss so both score the same parametrization. Unmatched queries learn presence=0.

### DN training (opt-in)

Each head accepts a `DNConfig` (default `enabled=False`). When `dn.enabled and self.training` is True, `compute_loss` runs a single decoder forward over `[matching; denoising]` queries:

- Denoising queries are derived from noised GT centroids via [`training.dn_training.build_dn_queries`](../training/dn_training.py) (per-sample padded to `dn.max_M`; `dn.groups` noised copies per GT). Anchors get the same `pos_query_mlp(PE(·))` treatment; content is the broadcast `dn_content_embedding` parameter.
- A static self-attention mask from `build_dn_attn_mask` blocks matching → denoising attention to prevent GT leakage; padded denoising slots are suppressed via `key_padding_mask`.
- The matching path computes the standard set-prediction loss; the DN path computes `dn_reconstruction_loss` (perm-equivariant L1 + presence BCE on un-noised GT). Total = `matching_loss + dn.loss_weight * dn_total`.
- DN is purely training-time auxiliary supervision. `forward_inference` always runs the matching-only path.

**Inference path** — `forward_inference` runs `_attend(features_per_branch)` (matching-only stack of decoder layers) and feeds the output to the geometry decoder. For each query whose `presence_logit > presence_threshold`, the decoder's vehicle-frame points are back-projected to UTM via [core.vrf.vrf_to_utm](../core/vrf.py) and emitted as a `MapElement(geometry=Polyline3D|Polygon3D, ...)`. With-classes heads pick the highest-probability class via `_argmax_class`.

## Shared helpers

- [_bev_bases.py](_bev_bases.py) — `_QueryHeadScaffold` template with shared `compute_loss` / `forward_inference`. Three concrete bases:
  - `BEVPolylineQueryHead` — single-class polyline (curb / road centerline).
  - `BEVPolylineWithClassesQueryHead` — per-class polyline (line markings: detect-then-classify in one head).
  - `BEVPolygonWithClassesQueryHead` — per-class polygon (polygon markings).
- [_classifier.py](_classifier.py) — `PerClassClassifier`. Independent-weights binary classifier per class; surfaced through `QueryHead.freeze_all_except_class`.
- [_constants.py](_constants.py) — `GROUND_MODALITY` etc. for `attend_to` lists.

## Concrete heads

| File | Class | Registry key | `output_element_types` | `attend_to` | `requires_branch_features` |
|---|---|---|---|---|---|
| [curbs.py](curbs.py) | `CurbsHead` | `head:curb` | `CURB` | `["ground"]` | `True` |
| [marking_line.py](marking_line.py) | `MarkingLineHead` | `head:marking_line` | `MARKING_LINE` (with `attributes.kind`) | `["ground"]` | `True` |
| [marking_polygon.py](marking_polygon.py) | `MarkingPolygonHead` | `head:marking_polygon` | `MARKING_POLYGON` (with `attributes.kind`) | `["ground"]` | `True` |
| [road_topology.py](road_topology.py) | `RoadTopologyHead` | `head:road_topology` | `LANE`, `RELATION` | `["ground"]` | `True` |
| [unified_seg.py](unified_seg.py) | `UnifiedSegHead` | `head:bev_unified_seg` | `CURB`, `MARKING_LINE`, `MARKING_POLYGON`, `LANE` (per-class via `attributes.kind`) | `["ground"]` | `False` |

Every query-based head's `forward_inference` runs the multi-layer decoder via `_attend(features_per_branch)` then dispatches to the externally-supplied `QueryGeometryDecoder`. `RoadTopologyHead` adds a post-decode endpoint-pairing pass to emit `RELATION` edges. `attend_to` lists stay `["ground"]` until Phase 1 plugs in aerial + camera.

[`UnifiedSegHead`](unified_seg.py) is the segmentation-fallback alternative — a single `SegformerForSemanticSegmentation` (encoder + MLP decoder + final 1×1 conv to all ground-element classes) bundled into one `nn.Module` that ignores `features_per_branch` and runs its own forward against `Sample.bev_image`. Its `requires_branch_features = False` lets the trainer / runner skip the ground branch's backbone forward whenever every enabled head is self-contained — eliminates roughly half the per-step compute in the unified-seg-only configuration. Per-class post-processing (`skeletonize_to_polylines` for line kinds, `contour_to_polygons` for polygon kinds — both in [_seg_postprocess.py](_seg_postprocess.py)) extracts `MapElement`s deterministically from the multi-class softmax output. See [docs/plans/segmentation_fallback.md](../../docs/plans/segmentation_fallback.md) for when to flip to it.

The unified-seg classifier emits **17 ground-element classes** (curb / lane-marking / lane-centerline / polygon-marking subset enumerated in [`core/class_taxonomy.py::CLASS_TO_KIND`](../core/class_taxonomy.py)). Three additional 3DHD polygon classes — `negation`, `symbol`, `text` (sourced from `Markings_Polygon_Negation.json` / `_Symbol.json` / `_Text.json`) — are **intentionally absent** from the taxonomy: adding them would change the final classifier dim from 17 → 20 and break `state_dict` loading on existing 17-channel checkpoints. Re-add them only when the head is retrained from scratch.

### Optional `forward_dense` for aggregation

A head MAY implement `forward_dense(features_per_branch, sample) -> dict[class_name, (H_bev, W_bev) float]` to expose per-class sigmoid masks in BEV pixel space. The optional method is consumed by the multi-frame raster aggregator in [src/aggregation/](../aggregation/README.md): each sample's masks splat into a global UTM tile grid, then are extracted + stitched end-of-run into one `MapElement` per real-world feature. Heads without `forward_dense` are silently skipped by the aggregator — they continue to emit per-sample elements through `forward_inference`. `UnifiedSegHead` is the only built-in dense head today.

Per-class post-processing for both `forward_inference` and the aggregator's extractor goes through [_seg_postprocess.py](_seg_postprocess.py): `skeletonize_to_polylines(mask, ..., split_branches=False)` for polyline kinds (the aggregator's extractor passes `split_branches=True` so skeletons fork at branch points instead of stitching across them), `contour_to_polygons(mask, ...)` for polygon kinds. Class metadata (`CLASS_TO_KIND`, `CLASS_TO_ELEMENT_TYPE`) and the `make_seg_map_element` constructor are shared via [core/class_taxonomy.py](../core/class_taxonomy.py) — both the per-sample head and the aggregator's extractor import from there so emitted shape stays consistent.

The package `__init__.py` imports each concrete head module to trigger the `@register_head` side-effects; `src/branches/__init__.py` imports `heads` so the registry is populated whenever the runtime touches branches.

## Per-head config schema

Each `configs/heads/<key>.yaml` declares:

| Key | Meaning |
|---|---|
| `decoder` | Registry key of the geometry decoder this head shares (`decoder:polyline` / `decoder:polygon`). The trainer instantiates each decoder once via [`build_heads_with_shared_decoders`](../training/setup.py) and passes it to every head that names it. The head reads `d_model` and `num_points` off the decoder — single source of truth, not duplicated in head kwargs. |
| `loss_weight` | Multiplier on the head's set-prediction loss inside the trainer's per-batch sum |
| `kwargs.in_channels` | Channel count of the modality features the head's projection layer receives |
| `kwargs.num_queries` | Detection-slot count (upper bound on instances per scene) |
| `kwargs.num_attn_heads` | Multi-head-attention head count inside each `DecoderLayer`'s self- and cross-attention |
| `kwargs.attn_dropout` | Dropout shared across self-attn / cross-attn / FFN inside every `DecoderLayer` |
| `kwargs.num_decoder_layers` (optional) | Stacked `DecoderLayer` count (default `3`) |
| `kwargs.ffn_hidden` (optional) | Per-layer FFN hidden dim (default `4 * d_model`) |
| `kwargs.presence_threshold` | Inference-time cutoff on the query presence logit |
| `kwargs.classes` (optional) | Per-class binary classifier names for with-classes heads |
| `kwargs.dn` (optional) | DN-DETR denoising-training settings (dict marshalled into [`DNConfig`](../training/dn_training.py)). Keys: `enabled`, `groups`, `max_M`, `noise_scale_pos`, `loss_weight`. Defaults make DN a no-op |

The decoder is held as a non-submodule reference (`object.__setattr__(self, "_decoder", decoder)` inside `_QueryHeadScaffold.__init__`) so the decoder's parameters do **not** appear in the head's `state_dict`. Decoder weights checkpoint independently under `<ckpt_dir>/decoders/<short_name>.pt`; per-class classifier weights checkpoint under `<ckpt_dir>/heads/<head_name>/<class>.pt` via `named_subcomponents`.
