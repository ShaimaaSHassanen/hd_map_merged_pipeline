# `fusion/` — query-based cross-modal fusion primitives

Heads ingest backbone features through per-head DAB-style queries that cross-attend to a `features_per_branch: dict[str, Tensor]` through a stack of transformer-decoder layers. This package owns the decoder-layer building block, positional encodings, the Hungarian matcher used at training time, the descriptor builder consumed by the runner, and the post-stage spatial dedup guard. The geometry decoder lives one folder over in [src/decoders/](../decoders/) — it is shared across heads of the same shape and trains as its own top-level component.

## Modules

| Module | Public surface | What it does |
|---|---|---|
| [decoder_layer.py](decoder_layer.py) | `DecoderLayer(d_model, num_heads, ffn_hidden, dropout)` | Standard transformer-decoder layer: self-attn → cross-attn → FFN, each with residual + LayerNorm (post-norm). Accepts `query_pos` (DAB-DETR positional queries), `attn_mask` (DN-DETR partition mask), `key_padding_mask` (padded denoising slots). Cross-attention concatenates per-modality token sequences keyed by the head's `attend_to`. `_QueryHeadScaffold` stacks `num_decoder_layers` of these. |
| [positional.py](positional.py) | `sin_pos_embedding_2d(H, W, d_model, device, dtype)` | 2D sinusoidal position embedding added to flattened backbone tokens before cross-attention. |
| [positional.py](positional.py) | `sin_pos_embedding_anchor_xy(anchor_xy, d_model)` | DAB-DETR anchor positional encoding (eq. 1-2): `(N, 2)` normalized BEV anchors → `(N, d_model)`. Each axis gets `d_model // 2` sin/cos channels at geometrically-spaced frequencies. Used by query-based heads to derive `query_pos` from per-query learnable anchors and from DN noised-GT centroids. |
| [hungarian.py](hungarian.py) | `Match`, `hungarian_match_batch(..., geometry_kind="polyline")` | One-to-one assignment between predicted queries and GT elements per batch sample using `scipy.optimize.linear_sum_assignment`. Geometry cost is permutation-equivariant L1 (forward/reverse for `"polyline"`; cyclic-rotation × reflection for `"polygon"`); presence cost is `1 - sigmoid(presence_logit)`. Caller passes the same `geometry_kind` to [`set_prediction_loss`](../training/losses_set.py) so matching and supervision agree on the equivalence class. |
| [query_descriptor.py](query_descriptor.py) | `build_descriptor_from_queries(*head_outputs) -> UnifiedDescriptor` | Concatenate every head's emitted `MapElement` list into one `UnifiedDescriptor`. The runner calls this after head dispatch. |
| [deduplication.py](deduplication.py) | `deduplicate_across_branches(descriptor)` | Final-stage spatial dedup guard. Element-type-grouped greedy NMS — sorts by confidence desc, drops same-type elements within `distance_threshold_m` of an already-accepted one. Per-head queries usually cover unique objects; this catches the rare cross-head collision. |

## Dedup rules

Element-type-grouped greedy NMS by confidence:
- For each `ElementType`, sort by confidence desc.
- For each candidate, drop if any already-accepted element of the same type is within `distance_threshold_m` (default 0.5 m) of the candidate's representative point.
- Representative point: `Point3D.xyz` for points, `OrientedBox3D.center` for boxes, polyline/polygon centroid for line/polygon geometries.

This is intentionally simple. If a type benefits from a richer rule (e.g. polyline IoU for lane markings), add it as a per-type branch in `_close_enough` and document here.

## Configuration — `configs/pipeline.yaml > fusion`

| Key | Default | Meaning |
|---|---|---|
| `distance_threshold_m` | `0.5` | Same-type elements within this radius (representative-point distance) are deduped — only the higher-confidence one is kept |

```yaml
fusion:
  distance_threshold_m: 0.5
```

Per-head cross-attention dimensions (`d_model`, `num_attn_heads`, `attn_dropout`) live under each head's `configs/heads/<key>.yaml > kwargs:` — `fusion/` itself has no model-level YAML.

## Roadmap Tasks

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 1 — Modality dropout in cross-attention

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Modality dropout in attention** — when a branch is absent (modality dropout, or 3DHD without camera), its features are zero-length; the attention mask handles this gracefully. | ⬜ | Forward with empty camera features doesn't crash; queries attend to remaining branches; output is finite | `training/README.md` Phase 1 |
