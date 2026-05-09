# THMA — Tencent HD Map AI System

**Citation**: Liu et al., *THMA: Tencent HD Map AI System for Creating HD Map Annotations*, AAAI 2023 (arXiv:2212.11123). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2212.11123).

## What THMA is

A **production HD-map labeling system** deployed at Tencent. Not a research SOTA paper — a deployment report describing how Tencent annotates 30,000+ km/day of HD-map data, with >90% of that volume auto-labeled (no human in the loop). The paper documents the system's three-stage training recipe and the active-learning loop that makes the auto-label rate sustainable.

## Pipeline (sec 3-4)

```
Data sourcing (LiDAR + GPS/IMU + RGB)
    ↓
Smart Data Processing  ─── 3D point-cloud branch (custom voxel encoder)
                       ─── 2.5D BEV branch  (SegFormer + segmentation head)
                       ─── 2D camera branch
    ↓
Map Making & Validation (human review of low-confidence)
    ↓
Compile & Release (every ~2 months)
```

## Three-stage training recipe

1. **Self-supervised MAE pre-training** (sec 4 — "Self-Supervised Pre-training")
   - Masked Autoencoder on unlabeled BEV crops.
   - "Deep encoder, lightweight decoder. Only unmasked patches fed to encoder; decoder processes learnable masked tokens for image inpainting."
   - Scale: 400,000+ km of HD-map data with "partially incomplete and inaccurate annotations."
   - Backbone: Vision Transformer (SegFormer encoder).

2. **Weakly-supervised pre-training** (sec 4 — "Weakly Supervised Pre-training")
   - Mine existing HD maps with noisy human annotations.
   - Filter via "non-last-night-area filtering" + "high-reliability area discrimination."
   - Pre-train on noisy labels, then fine-tune on clean subset.

3. **Supervised fine-tuning**
   - Final stage on cleanly labeled subset (~1,000 km).
   - Focal loss for class imbalance.

## Detection paradigm — **the key architectural choice**

> "For all 2D elements, we selected SegFormer, a segmentation-based vision transformer structure, as the backbone for 2.5D BEV image detection." (sec 4 — "Automatic Ground Element Detection")

**THMA outputs per-pixel semantic + instance segmentation maps**, then post-processes them into vector polylines via skeletonization / connected-components / Bezier fitting. It is **NOT** a DETR-style query-based vectorizer.

For 3D elements (poles, signs, lights), THMA uses a "unified descriptor" — predicting `(apex, base)` points for poles instead of bounding boxes, since vertical objects have no meaningful yaw.

## Reported results

- **>90% automation rate** (auto-label without human intervention)
- **30,000+ km/day** throughput at peak
- **>10× speed-up** over manual annotation
- **1,000+ workers** using it as their primary tool
- Iteration cycle: 1-2 weeks (closed-loop), 2 months for production releases

No per-class AP/F1 numbers reported — it's a deployment paper, not a benchmark paper.

---

## How THMA compares to this project's current architecture

| Aspect | THMA | This project (current) |
|---|---|---|
| BEV backbone | SegFormer | SegFormer ✓ (same) |
| Detection paradigm | **Segmentation** → post-hoc vectorize (skeletonization / Bezier fit) | **Query-based DETR** → direct vector regression (Hungarian-matched set prediction) |
| Per-class output | Semantic mask + instance ID per pixel | One query per (potential) instance, presence-thresholded |
| Pre-training implemented | MAE + weakly-supervised on 400k km | **Stubbed but not implemented** — only ImageNet-pretrained SegFormer loaded |
| Training data scale used | 400k km (weak) + 1k km (clean) | 3DHD CityScenes (~57k train samples; ~127 km of road) |
| Convergence behavior | Stable (segmentation is mature) | Unstable (DETR slow convergence; current pathology: 11 cm scribbles) |
| Vector output quality | Post-process artifacts; depends on skeletonization | Native; lossless if model converges |
| Active-learning loop | Implemented + deployed | Implemented (`scripts/ingest_review.py` + review queue) |
| 3D detection | Custom unified descriptor | Stubbed (Phase-3 aerial branch) |

## Where this project diverges from THMA — and why

Two material divergences:

1. **Detection paradigm**: query-based vs segmentation. This is a **deliberate modernization** following the MapTR / MapTRv2 / StreamMapNet line of papers (post-2022). Modern direction because:
   - Native vectorization avoids the lossy rasterize → segment → skeletonize → vectorize round-trip.
   - Query-based heads naturally support per-class fine-tuning (the per-class active-learning loop the project explicitly targets).
   - Cross-modal heads with `attend_to=[ground, aerial, camera]` are a clean abstraction over multi-modal fusion that segmentation makes awkward.

2. **Pre-training**: stubbed. THMA's results lean heavily on the MAE + weakly-supervised stages happening *before* the supervised loss. The project's `pretrain_ground.py` has the scaffolding but the actual training loops raise `NotImplementedError`.

The first divergence is **the right call strategically** but **a hard engineering problem**. The second is **a temporary gap** — known, on the roadmap.

## Things to mirror from THMA in our project

- **MAE pre-training**: high-confidence speedup once heads converge; addresses missing-label noise specifically.
- **Weakly-supervised pre-training**: extends training data 100×+ at low cost; teaches the heads to ignore label noise (auto-labels from existing maps).
- **Closed-loop active learning** (already done — `scripts/ingest_review.py`).
- **Focal loss for class imbalance** (already done — see per-head loss configs).

## Things to *not* mirror from THMA

- **Segmentation-then-vectorize detection paradigm**: the project chose query-based for sound architectural reasons (per-class fine-tuning, multi-modal heads). Pivoting here throws away PR-3c through PR-7's worth of work.

## Bottom line

THMA is the right reference for **pre-training strategy, active-learning loop design, and the SegFormer backbone choice**. It is **not** the right reference for the head architecture — the project has already moved past THMA's segmentation paradigm to a query-based one. For the head architecture, the right references are MapTR (foundational query-based HD-map paper), DAB-DETR (anchor queries), DN-DETR (denoising training), and DINO (the union of those).
