# MapTR — Structured Modeling and Learning for Online Vectorized HD Map Construction

**Citation**: Liao et al., *MapTR: Structured Modeling and Learning for Online Vectorized HD Map Construction*, ICLR 2023 (arXiv:2208.14437). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2208.14437) · [Reference impl](https://github.com/hustvl/MapTR).

## What it is

**The foundational paper for query-based HD-map vectorization.** Adapts the DETR paradigm specifically to the HD-map problem: predicts vectorized polylines and polygons (lane markings, pedestrian crossings, road boundaries) directly from BEV features.

## What problem it solves

Prior HD-map methods (HDMapNet, VectorMapNet) either:
- Used segmentation followed by post-hoc vectorization (lossy + slow), OR
- Used auto-regressive decoders to emit points one-by-one (slow inference).

MapTR introduces a **parallel** end-to-end vectorized prediction with a DETR-like transformer.

## Key contributions

### 1. Hierarchical query embedding (sec 3.2)

Each map element is represented as a fixed-size point set. Queries are organized hierarchically:

```
N_inst × N_pts queries total
  ├── Instance-level queries (N_inst)        — one per potential element
  └── Point-level queries (N_pts per inst)   — one per control point of an element
```

For each instance, instance-level query encodes "which element type" and point-level queries encode "where each control point goes."

### 2. Permutation-equivalent point loss (sec 3.3)

A key observation: a polyline is the same regardless of vertex order direction (forward or reverse), and a polygon is the same under any cyclic rotation. **MapTR's loss accounts for this** by matching predicted point sets to GT point sets under all valid permutations and taking the minimum-cost match. Without this, the loss penalizes the model for "the same polyline drawn the other way," which is meaningless and slows convergence.

For polylines: 2 permutations (forward, reverse).
For polygons of `N_pts`: `2 × N_pts` permutations (rotations × reflection).

### 3. Hierarchical bipartite matching (sec 3.3)

Two-level Hungarian matching:
- **Outer loop**: instance-level matching — match `N_inst` predicted instances to GT instances by class + geometry cost.
- **Inner loop**: point-level matching — for each matched (pred, GT) instance pair, match the `N_pts` predicted points to the GT points under the permutation-equivalent loss.

### 4. Auxiliary losses

- **Point-to-point loss**: L1 distance between predicted and GT vertices (under best permutation).
- **Edge-direction loss**: cosine similarity between predicted and GT edge vectors. Encourages the model to get the *direction* of each edge right, not just the endpoint locations.

## Architecture

```
Multi-view camera images (or LiDAR BEV)
    ↓
Backbone (ResNet-50)
    ↓
2D-to-BEV transform (BEVFormer / GKT / IPM)
    ↓
BEV features (200 × 100 grid, 256-D)
    ↓
Transformer encoder (1-6 layers, deformable attention)
    ↓
Transformer decoder (6 layers, deformable cross-attention + self-attention)
    ↑
Hierarchical queries (N_inst × N_pts × D)
    ↓
Per-instance: class head, point set head
```

## Defaults (nuScenes)

| Knob | Value |
|---|---|
| `N_inst` (instances) | 50 |
| `N_pts` (points per polyline / polygon) | 20 |
| Decoder layers | 6 |
| Hidden dim `D` | 256 |
| Backbone | ResNet-50 |
| Training schedule | 24 epochs nuScenes |
| BEV grid | 200×100 (50m × 25m) |

## Reported results

- **MapTR (24 epochs)**: 50.3 mAP on nuScenes (camera-only)
- **MapTR-nano**: 25.1 FPS real-time (lighter config)
- Outperforms HDMapNet, VectorMapNet on nuScenes

(MapTRv2 — followup paper — improves to 61.5 mAP with auxiliary one-to-many matching, similar to Group-DETR.)

## Relevance to this project

**MapTR-class head architecture is wired in.** Concrete touch-points:

1. **Permutation-equivariant point loss** — implemented in [`src/training/losses_perm.py`](../../../src/training/losses_perm.py): `min_l1_polyline` (forward / reverse) and `min_l1_polygon` (cyclic rotation × reflection). Both the matcher (`fusion.hungarian._l1_geometry_cost`, dispatched via `geometry_kind`) and the per-pair geometry term in [`src/training/losses_set.py`](../../../src/training/losses_set.py) call through the same primitives, so matching costs and the supervised loss agree on the equivalence class.

2. **Edge-direction loss** — `losses_perm.edge_direction_loss` ( `1 - mean(cos)` over consecutive edge vectors; closing edge included for polygons). Threaded into `set_prediction_loss` against the L1-best-aligned GT (`best_perm_gt(..., geometry_kind)`) so L1 and edge-direction supervise the same parametrization.

3. **Multi-layer transformer decoder** — `_QueryHeadScaffold` stacks `num_decoder_layers` (default `3`) [`DecoderLayer`](../../../src/fusion/decoder_layer.py)s (self-attn → cross-attn → FFN, post-norm). Provides the foundation for iterative refinement (anchor / box updates per layer remain a follow-up).

4. **Per-element query slot** — each head's `num_queries` corresponds to MapTR's instance-level slot count. Per-instance point-level queries (the explicit hierarchical decomposition) remain a possible refinement; current heads emit all `K` vertices in one decode pass.

**Differences worth noting**:
- We use vanilla MultiheadAttention (no deformable attention). Migrating to deformable attention is a significant infra investment and is intentionally deferred.
- Our project is offline (server-based, no latency budget), so heavier per-sample configs (more layers, larger `N_pts`) are affordable.
