# `fusion/` — query-based cross-modal fusion primitives

Heads ingest backbone features through per-head learnable queries that cross-attend to a `features_per_branch: dict[str, Tensor]`. This package owns the cross-attention block, the Hungarian matcher used at training time, the descriptor builder consumed by the runner, and the post-stage spatial dedup guard. The geometry decoder lives one folder over in [src/decoders/](../decoders/) — it is shared across heads of the same shape and trains as its own top-level component.

## Modules

| Module | Public surface | What it does |
|---|---|---|
| [cross_attention.py](cross_attention.py) | `CrossAttentionBlock(d_model, num_heads, dropout)` | Multi-head cross-attention with multi-modal `kv`. Queries `(B, N, D)` attend to a per-modality dict of token sequences `{modality: (B, L_m, D)}`; modalities listed in the head's `attend_to` participate, others are ignored. |
| [positional.py](positional.py) | `sin_pos_embedding_2d(H, W, d_model, device, dtype)` | 2D sinusoidal position embedding added to flattened backbone tokens before cross-attention. |
| [hungarian.py](hungarian.py) | `Match`, `hungarian_match_batch(...)` | One-to-one assignment between predicted queries and GT elements per batch sample using `scipy.optimize.linear_sum_assignment`. Cost = L1 geometry distance + optional per-class negative-log-prob. |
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

### Phase 3 — Modality dropout in cross-attention

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Modality dropout in attention** — when a branch is absent (modality dropout, or 3DHD without camera), its features are zero-length; the attention mask handles this gracefully. | ⬜ | Forward with empty camera features doesn't crash; queries attend to remaining branches; output is finite | `training/README.md` Phase 3 |
