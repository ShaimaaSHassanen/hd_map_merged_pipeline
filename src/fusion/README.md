# `fusion/` — combine branch outputs into a unified descriptor

Two stages:

1. **`build_unified_descriptor`** ([descriptor_fusion.py](descriptor_fusion.py)) — concatenate per-branch element lists into a single `UnifiedDescriptor` (THMA Eq. 1).
2. **`deduplicate_across_branches`** ([deduplication.py](deduplication.py)) — drop elements detected by both branches (e.g. low signs near the ground-aerial boundary), keeping the higher-confidence one.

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

## What's wired today

Both stages are functional with the simple distance-based dedup. The simple rule is sufficient for the foundation smoke test and most aerial elements. Per-type refinements can be added when specific heads' outputs warrant it.

## Roadmap Tasks

The current `fusion/` is a **post-processing dedup layer** — branches independently produce `MapElement`s and we merge them after the fact. Phase 1 replaces this with **query-based fusion** at the feature level: per-head learnable queries cross-attend to the modality backbones each head needs, then decode to vectors.

The legacy distance-based dedup stays as a final guard against any duplicate detections that survive the cross-modal queries (rare but possible when two queries collide).

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 1 — Query-based fusion + learnable vector decoders

Foundational scaffold. Cross-attention block, per-head `attend_to`, learnable polyline / polygon / point+attrs / lane-graph decoders. Single-modality at this point — only ground exists, so `attend_to` lists are all `["ground"]` until Phase 4 lands aerial + camera.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`fusion/cross_attention.py`** — multi-head cross-attention block: queries `(N, D)` × per-branch features `(B_g + B_a + B_c, D)` → fused queries `(N, D)`. Standard Transformer block (MHA + LN + MLP). | ⬜ | Forward shape contract: `cross_attend(queries, branch_features)` → same-shape queries; gradient flow verified | None |
| **Per-head fusion config** — each `QueryHead` declares `attend_to: list[str]` (subset of `{ground, aerial, camera}`); the cross-attention layer masks out branches not in the list. | ⬜ | Lane-marking head's queries attend only to declared branches (verified by zeroing other branches' features and checking output unchanged) | `branches/README.md` Phase 1 (head ABC carrying `attend_to`) |
| **Vector decoders** | | | |
| → `decoders/polyline.py` | ⬜ | Query → polyline: regress N vertices in BEV pixel space + per-vertex confidence; vectorize via curve-aware simplification (Douglas-Peucker) | `branches/heads/lane_marking.py`, `curbs.py` |
| → `decoders/polygon.py` | ⬜ | Query → polygon: regress M vertices in BEV pixel space; closes back to first vertex | `branches/heads/marking_polygon.py` |
| → `decoders/point_attrs.py` | ⬜ | Query → point in 3D + `(size_m, yaw_deg)` attributes; replaces `OrientedBox3D` everywhere | `branches/heads/traffic_sign.py`, `traffic_light.py`, `pole.py` |
| → `decoders/lane_graph.py` | ⬜ | Query pairs → graph edges (predecessor / successor / merge / split); decoder predicts edge existence + edge type | `branches/heads/road_topology.py` |
| **Adapt the legacy dedup** — keep `deduplicate_across_branches` as a final-stage guard. Most duplicates should be eliminated by per-head queries (queries learn to cover unique objects), but the dedup is cheap insurance. | ⬜ | Existing dedup tests still pass; new test: 2 colliding queries → 1 output element | None (existing code) |
| **Drop `descriptor_fusion.build_unified_descriptor`'s "concat per-branch lists" pattern** — under query-based fusion, there's only one list (the queries' decoded outputs). Update the function or rename to `build_descriptor_from_queries`. | ⬜ | `pipeline/runner.py` calls the new entry point; legacy callers updated | `pipeline/README.md` Phase 1 |

### Phase 5 — Modality dropout in cross-attention

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Modality dropout in attention** — when a branch is absent (modality dropout, or 3DHD without camera), its features are zero-length; the attention mask handles this gracefully. | ⬜ | Forward with empty camera features doesn't crash; queries attend to remaining branches; output is finite | `training/README.md` Phase 5 |
