# DN-DETR — Accelerate DETR Training by Introducing Query DeNoising

**Citation**: Li et al., *DN-DETR: Accelerate DETR Training by Introducing Query DeNoising*, CVPR 2022 / TPAMI 2024 (arXiv:2203.01305). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2203.01305) · [Reference impl](https://github.com/IDEA-Research/DN-DETR).

## What it solves

DETR's slow convergence (~500 epochs on COCO). Root cause identified: **bipartite-matching instability** during training — the same prediction gets assigned to different GT objects across iterations, creating inconsistent gradient signal, especially in the early epochs when predictions are noisy.

## The trick

In addition to the regular learnable queries (the "matching part"), feed **noised GT boxes** into the decoder as extra queries (the "denoising part"). Train the decoder to **reconstruct the original GT** from these noised inputs — a denoising auxiliary task that bypasses Hungarian matching entirely.

Result: same performance as vanilla DETR baseline in **half the epochs (2× speedup)**; +1.9 AP at the same epoch count. The trick generalizes — works on Faster R-CNN, Mask2Former, Anchor DETR, Deformable DETR.

## Algorithm (sec 4.3-4.5)

### Noise schedule

For each GT box, generate `P=5` noised copies (groups). For each:

- **Center shift**: add `(Δx, Δy)` where `|Δx| < λ₁·w/2`, `|Δy| < λ₁·h/2` with `λ₁ ∈ (0,1)`. Default `λ₁ = 0.4`.
- **Box scaling**: sample `w' ∈ [(1−λ₂)w, (1+λ₂)w]`, `h'` similar. Default `λ₂ = 0.4`.
- **Label flip**: with probability `γ`, flip the GT class label to a random other class.

### Query construction

Each denoising query encodes the noised box as a positional embedding (DAB-style sinusoidal PE of `(x', y', w', h')`) plus a label embedding for the (possibly flipped) class.

### Attention mask (sec 4.4, eq. 7)

Total queries: `W = P·M + N` where `M = num_GT` and `N = num_matching_queries`. Mask `a_ij = 1` (block) iff:

```
j < P·M  AND  ⌊i/M⌋ ≠ ⌊j/M⌋   (different denoising groups can't see each other)
j < P·M  AND  i ≥ P·M           (matching queries can't see denoising)
```

Otherwise `a_ij = 0` (allowed). Without this mask, denoising training compromises performance (Table 5).

### Loss

- Matching queries: standard Hungarian matching + L1 + GIoU + focal (as DAB-DETR).
- Denoising queries: direct one-to-one assignment to the source GT they were noised from. Same L1 + GIoU + focal terms; no Hungarian.

### Inference

Denoising part is **stripped at inference** — only the matching part runs. Zero inference cost.

## Defaults

| Knob | Default |
|---|---|
| Number of denoising groups `P` | 5 |
| Center-shift noise scale `λ₁` | 0.4 |
| Box-scaling noise scale `λ₂` | 0.4 |
| Label flip rate `γ` | 0.2 (typical; varies by paper Table) |

## Relevance to this project

**Implemented as opt-in DN training in [`src/training/dn_training.py`](../../../src/training/dn_training.py)** — gated per-head via [`DNConfig`](../../../src/training/dn_training.py) (default `enabled=False`); `_QueryHeadScaffold.compute_loss` runs `[matching; denoising]` concat through the decoder when DN is on and the head is in training mode. Adapted for polyline / polygon outputs:

- Anchor noise = centroid-shift of each GT element in normalized BEV space (`noise_scale_pos`, default `0.4`). The denoising query carries the noised positional encoding; content is a single broadcast `dn_content_embedding` parameter (no per-class label embedding for the first cut — single-label adaptation of DN-DETR sec 4.5).
- Reconstruction target = the original (un-noised) polyline / polygon vertices in VRF. `dn_reconstruction_loss` is perm-equivariant L1 + presence BCE on the "all DN slots are real GT" target.
- Static self-attention mask (`build_dn_attn_mask`) blocks matching → denoising attention; padded denoising slots are suppressed via `key_padding_mask`. Single-group default (`P=1`); multi-group is a follow-up.
- DN is stripped at inference: `forward_inference` always runs the matching-only path, so DN has zero inference cost.

The decoder self-attention prerequisite is satisfied by [`DecoderLayer`](../../../src/fusion/decoder_layer.py)'s self-attn → cross-attn → FFN structure. The current adaptation skips DN-DETR's box-scaling and label-flip noise (no axis-aligned extents on polylines; per-class label embeddings are an extension).
