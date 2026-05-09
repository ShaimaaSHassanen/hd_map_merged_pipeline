# VectorMapNet — End-to-end Vectorized HD Map Learning

**Citation**: Liu et al., *VectorMapNet: End-to-end Vectorized HD Map Learning*, ICML 2023 (arXiv:2206.08920). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2206.08920) · [Project page](https://tsinghua-mars-lab.github.io/vectormapnet/).

## What it is

The **direct predecessor to MapTR**. First end-to-end *vectorized* HD-map learning pipeline that doesn't require post-hoc rasterize-then-vectorize. Outputs a *sparse set of polylines* directly from BEV features. Predates MapTR by a few months and uses an auto-regressive vertex generator instead of MapTR's parallel point set.

## Architecture (sec 3, Fig. 2)

Three stages:

```
Multi-modal sensor input (camera + LiDAR + radar)
    ↓
(a) Multi-modal feature extractor                    → BEV features
    ↓
(b) Map element detector                             → element queries → element bounds + class
    ↓
(c) Polyline generator (auto-regressive transformer) → sequence of vertex coordinates
```

### (b) Map element detector — DETR-style queries

Uses learnable element queries that cross-attend to BEV features (familiar territory). Each query predicts:
- An element class (lane divider / boundary / pedestrian crossing / lane centerline).
- A coarse element-level descriptor (bounding region + key-points).

### (c) Polyline generator — the key difference vs MapTR

**Auto-regressive vertex emission.** Given an element-level descriptor, a transformer decoder emits vertices **one at a time**: vertex 0, then vertex 1, then vertex 2, ... until an end-of-sequence token. This contrasts with MapTR's *parallel* emission of all `N_pts` vertices at once.

Trade-offs:
- **Pro**: variable-length polylines (a 3-vertex curb and a 50-vertex lane line both fit naturally). MapTR fixes `N_pts` per element.
- **Pro**: vertex-by-vertex generation can capture finer geometry (each vertex conditions on previous ones).
- **Con**: slow inference (`O(N_pts)` sequential decoder calls per element).
- **Con**: harder to train (auto-regressive teacher-forcing has its own pathologies).

## Reported results

VectorMapNet → MapTR comparisons (from MapTR paper Table 4): MapTR matches or beats VectorMapNet on accuracy with much lower inference time (parallel decoder). VectorMapNet's auto-regressive decoder hurt the inference-speed numbers MapTR was optimizing for.

## Polylines are *directional*

> "Since our polylines are directional, we can infer drivable area of a map." (sec 1)

This is interesting for HD-map use: lane direction matters for routing. MapTR also handles direction via its permutation-equivalent loss (with a "forward" preferred orientation), but VectorMapNet bakes direction into the auto-regressive generation order.

## Relevance to this project

**Probably not the right base** for our heads, even with the offline-server context, for two reasons:

1. **Auto-regressive decoders are harder to train and don't parallelize on GPU during inference.** Even offline, they're slower for the same accuracy than MapTR's parallel approach. The "offline" justification (no latency budget) doesn't outweigh the training-time pain.
2. **MapTR's permutation-equivalent loss subsumes VectorMapNet's directional encoding.** You can recover most of VectorMapNet's directional benefit by configuring MapTR's loss to prefer forward orientation.

**However, two ideas worth borrowing from VectorMapNet**:

- **Variable-length polylines via end-of-sequence token**: useful for datasets where polyline lengths span a wide range. Could be added on top of MapTR as an extension.
- **Two-stage detection (element-level → vertex-level)**: MapTR's hierarchical query embedding is a related idea. VectorMapNet's two-stage explicit pipeline is conceptually cleaner; MapTR's hierarchical queries integrate it into one decoder.

## Bottom line

Read for context, **don't build on it**. MapTR's parallel decoder is strictly faster to train and infer; the only reason to prefer VectorMapNet is variable-length polylines, which is a Phase-X extension we can add to MapTR if needed.
