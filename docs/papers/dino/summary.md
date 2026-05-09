# DINO — DETR with Improved DeNoising Anchor Boxes

**Citation**: Zhang et al., *DINO: DETR with Improved DeNoising Anchor Boxes for End-to-End Object Detection*, ICLR 2023 (arXiv:2203.03605). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2203.03605) · [Reference impl](https://github.com/IDEA-Research/DINO).

## What it is

The aggregator. **DINO = Deformable DETR (base) + DAB-DETR (anchor queries) + DN-DETR (denoising) + 3 new tricks**.

Three new contributions on top of the prior stack:

1. **Contrastive Denoising Training (CDN)** — extends DN-DETR's noise to two scales: positive (small noise → learn to recover the GT) AND negative (large noise → learn to predict "no object"). Reduces duplicate predictions.
2. **Mixed Query Selection** — query positional embeddings come from top-K encoder features (a class-agnostic regression head on encoder output picks the best K candidate proposals); content embeddings stay learnable. Inspired by two-stage Faster R-CNN.
3. **Look Forward Twice** — gradient from layer `i+1`'s loss flows back to layer `i`'s box prediction (in addition to its own). Improves layer-wise refinement.

## Results

- **49.4 AP on COCO in 12 epochs** with ResNet-50 (vs DN-DETR's 46.0 AP at 12 epochs)
- **51.3 AP in 24 epochs** with the same backbone
- **63.3 AP** with SwinL backbone after pretraining on Objects365
- New SOTA on COCO test-dev when published

## Architecture (sec 3.1)

> "DINO contains a backbone, a multi-layer Transformer encoder, a multi-layer Transformer decoder, and multiple prediction heads. Following DAB-DETR, we formulate queries in decoder as dynamic anchor boxes... We also adopt deformable attention from Deformable DETR."

So DINO **inherits**:
- **Backbone**: any (ResNet-50, Swin-L commonly used)
- **Encoder**: multi-layer Transformer with deformable self-attention
- **Decoder**: 6-layer Transformer with deformable cross-attention + DAB anchor queries + DN training

DINO **adds**:
- 2-stage encoder query selection (mixed query selection)
- Contrastive denoising on top of DN
- Look-forward-twice refinement gradient flow

## Infrastructure dependencies

| Component | Required from | Implementation cost |
|---|---|---|
| Deformable attention | Deformable DETR (Zhu et al., 2020) | High — CUDA kernel; pure-PyTorch fallback ~3× slower |
| DAB anchor queries | DAB-DETR (Liu et al., 2022) | Medium — refactor query/positional embedding + iterative refinement |
| DN denoising | DN-DETR (Li et al., 2022) | Low-medium — noise generator + attention mask + reconstruction loss |
| Contrastive DN | DINO sec 3.2 | Low (incremental on top of DN) |
| Mixed query selection | DINO sec 3.3 | Medium — needs encoder-side classification + top-K selection |
| Look forward twice | DINO sec 3.4 | Low — gradient detach pattern |

## Relevance to this project

**DINO is the SOTA target architecture** for query-based detection — the union of every trick that's been shown to work post-DETR. For this project, full DINO is the **eventual** target but probably not the **first** target because:

1. The biggest wins are from DAB + DN (the foundational layers). Full DINO adds +3-5 AP on top of DAB+DN, which is meaningful but secondary to "going from broken to working."
2. Deformable attention requires significant infrastructure work that has implications beyond just the heads (encoder side too).
3. Contrastive DN and mixed query selection assume the prior stack is in place.

**Recommended path** for the project:
1. **Phase A**: DAB anchor queries + self-attention between queries + multi-layer decoder. Foundation. (~3-4 days)
2. **Phase B**: DN denoising on top. (~2 days)
3. **Phase C**: Promote to full MapTR-style head architecture (which uses similar foundations + permutation-equivalent point loss). (~3-5 days)
4. **Phase D**: Optional DINO upgrades (deformable attention, contrastive DN, mixed query selection) once D's marginal gains become worth the engineering cost. (~5-7 days)

Phases A+B = the "fix the convergence pathology" milestone. Phase C = the "match HD-map SOTA" milestone. Phase D = the "exceed HD-map SOTA" milestone.
