# DAB-DETR — Dynamic Anchor Boxes are Better Queries for DETR

**Citation**: Liu et al., *DAB-DETR: Dynamic Anchor Boxes are Better Queries for DETR*, ICLR 2022 (arXiv:2201.12329). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2201.12329) · [Reference impl](https://github.com/IDEA-Research/DAB-DETR).

## What it solves

Two issues with vanilla DETR queries:
1. **Queries are abstract embeddings** with no clear spatial interpretation — model has to learn from scratch where each query "looks."
2. **No iterative spatial refinement**: each decoder layer outputs final box predictions; there's no notion of "this query is associated with anchor `A_q`, refine it layer by layer."

## The trick

Reformulate queries as **(anchor box, content)** pairs:

```
Q_q = (A_q, C_q)  where  A_q = (x_q, y_q, w_q, h_q) ∈ ℝ⁴
                         C_q ∈ ℝ^D  (learnable content embedding)
```

The anchor `A_q` is **directly used as the positional query** — no abstract intermediate. Each decoder layer outputs an anchor refinement `ΔA_q`, and the next layer uses `A_q + ΔA_q`. After L layers, the final anchor IS the predicted box.

Result: simpler, more interpretable queries; faster convergence; +0.5-1 AP over Conditional DETR (sec 5).

## Algorithm (sec 3.2-3.3)

### Positional query

```
P_q = MLP(PE(A_q))                                 (eq. 1)
PE(A_q) = Cat(PE(x_q), PE(y_q), PE(w_q), PE(h_q))   (eq. 2)
```

`PE: ℝ → ℝ^(D/2)` is sinusoidal positional encoding. `MLP: ℝ^(2D) → ℝ^D` is a 2-layer MLP shared across decoder layers.

### Self-attention (eq. 3)

```
Q = C + P,  K = C + P,  V = C
```

Position is added (not concatenated) to content for query/key.

### Cross-attention (eq. 4)

```
Q = Cat(C, PE(x, y) · MLP_csq(C))    (concatenate content with conditional spatial query)
K_xy = Cat(F_xy, PE(x, y))             (image features + 2D pos enc)
V_xy = F_xy
```

The `MLP_csq(C)` is a "conditional spatial query" — content-conditioned scale factor on the positional embedding. Inspired by Conditional DETR.

### Width/height-modulated attention (sec 3.3, eq. 9)

The pre-softmax attention map is divided by the anchor's `(w_q, h_q)` to produce a positional prior shaped like an oval matching the anchor's aspect ratio. This means a tall anchor naturally attends to a tall region of the image.

### Layer-by-layer anchor refinement

Each decoder layer outputs `ΔA_q = (Δx, Δy, Δw, Δh)`; next layer uses `A_q ← A_q + ΔA_q`. After L layers, the final `A_q` is the box prediction.

## Defaults (in reference impl)

| Knob | Value |
|---|---|
| Number of decoder layers | 6 |
| `num_queries` | 300 (COCO) |
| Anchor init | learnable, init from random or from encoder output |
| `MLP_csq` hidden dim | `D` |
| `D` (decoder dim) | 256 |

## Relevance to this project

**Implemented in [`src/heads/_bev_bases.py`](../../../src/heads/_bev_bases.py).** Adapted for polyline / polygon heads (no `(w, h)` box dimensions):

```
anchor_xy: nn.Parameter(N, 2)              # learnable per-query BEV position, grid-init in [-0.9, 0.9]
content_query: nn.Parameter(N, D)          # learnable content embedding
query_pos = pos_query_mlp(sin_pos_embedding_anchor_xy(anchor_xy, D))
```

`sin_pos_embedding_anchor_xy` (see [`src/fusion/positional.py`](../../../src/fusion/positional.py)) is the eq. 1-2 anchor encoding (`PE: ℝ → ℝ^(D/2)`, concatenated for x and y); `pos_query_mlp` is the 2-layer MLP shared across decoder layers. Queries follow the DAB-DETR formulation `Q = K = C + P, V = C` inside each [`DecoderLayer`](../../../src/fusion/decoder_layer.py).

The grid-initialized anchors give queries deterministic spatial diversity from step 0 — the most direct fix for the DETR pathology where every query collapses to the same prediction. The same `(anchor, content)` shape is reused for DN-DETR denoising queries (centroid-shifted GT anchors + a single broadcast `dn_content_embedding` parameter), so DAB and DN compose naturally.

The current implementation skips two DAB-DETR refinements:
- **Iterative anchor refinement** (per-layer `ΔA_q` updates) — heads predict geometry directly from the final layer's content tokens; anchors are static. A natural follow-up.
- **Width/height-modulated attention** — no canonical box size for polylines. Skipped.
