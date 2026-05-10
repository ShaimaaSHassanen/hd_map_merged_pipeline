# PivotNet — Vectorized Pivot Learning for End-to-end HD Map Construction

**Citation**: Ding et al. (Megvii), *PivotNet*, ICCV 2023 (arXiv:2308.16477). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2308.16477) · [Reference impl](https://github.com/wenjie710/PivotNet).

## What it solves

MapTR / MapTRv2 represent map elements as **fixed-length point sets** (e.g. 20 evenly-sampled points per polyline). This wastes capacity on straight segments and underrepresents corners. PivotNet predicts **variable-length pivot points** — only the geometrically meaningful vertices — and infers the polyline by linearly interpolating between them.

## Architecture

**BEV encoder + DETR-style decoder + variable-length point output**:

1. **Encoder**: standard BEV view-transform (LSS or geometry-based, swappable). Camera-only in the published version.

2. **Decoder**: instance-level queries cross-attend to BEV memory. The novelty is the **point-to-line mask module** (sec 3.3) — encodes a learned "is this point a pivot or a non-pivot?" signal so each instance query can emit a variable-length polyline.

3. **Pivot dynamic matching** (sec 3.4) — instead of MapTR's permutation-equivalent matching over a fixed-length point set, PivotNet matches a predicted pivot sequence against the GT pivot sequence using a dynamic programming alignment. Handles the variable-length case directly.

4. **Dynamic vectorized sequence loss** — supervises position + the pivot/non-pivot binary classification together.

## Modality handling

- **Single-modal** (camera-only) in the published version.
- No multi-modal extension — orthogonal contribution to BEVFusion / MapTRv2's fusion work.

## Output decoder shape

- **One unified DETR-style decoder** like MapTRv2 — single decoder, class-conditional queries, no per-element-type splits.
- Variable-length per-instance output (5-30 pivots typical) instead of MapTR's fixed 20.
- Per-instance Hungarian matching at the instance level; pivot-sequence DP-matching at the point level.

## Online vs offline

**Online** — single-pass perception, no temporal fusion.

## Takeaway for this project

The pivot-points idea is **directly relevant** to your geometry decoder. MapTR's fixed-N-points representation forces every polyline (a straight curb 30m long, a curvy lane edge, a 4-vertex crosswalk) into the same point budget — the network has to learn to redundantly sample straight segments. PivotNet's variable-length output is more compact and arguably easier to learn on long thin elements like curbs and lane markings.

Concrete adoption path: replace your `QueryGeometryDecoder`'s fixed `num_points` output with a `(pivot_xy, is_pivot_logit)` per-point output. Decode by keeping points where `is_pivot_logit > 0` and interpolating between them. This is one of the cleanest per-shape-decoder upgrades you could make without changing the rest of your DETR pipeline.

It's also the **alternative to dense segmentation post-process** — your `UnifiedSegHead` extracts polylines via skeletonization (lossy, irregular); PivotNet's pivot decoder gets you the same variable-length polyline output but learned end-to-end, geometry-aware.
