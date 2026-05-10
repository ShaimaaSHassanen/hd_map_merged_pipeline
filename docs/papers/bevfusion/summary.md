# BEVFusion — Multi-Task Multi-Sensor Fusion with Unified BEV Representation

**Citation**: Liu et al. (MIT-HAN-Lab), *BEVFusion*, ICRA 2023 (arXiv:2205.13542). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2205.13542) · [Reference impl](https://github.com/mit-han-lab/bevfusion).

## What it solves

Sensor fusion approaches at the time were dominated by **point-level fusion** — decorate LiDAR points with camera features sampled by projection. This is **lossy**: the sparse camera-to-LiDAR projection throws away most of the camera image, hindering semantic-heavy tasks like map segmentation. BEVFusion proposes the alternative: fuse in **BEV feature space** so both modalities preserve their semantic density.

## Architecture

**Per-modality encoders → BEV-space alignment → unified BEV decoder → multi-head output**:

1. **Camera path**: Swin-T backbone → BEV view-transformer (LSS-style depth lifting). The depth lifting was the historical bottleneck — they engineer a custom **BEV pooling kernel** that's 40× faster than the naive Lift-Splat implementation.

2. **LiDAR path**: VoxelNet / PointPillars backbone → BEV.

3. **Fusion**: **concatenation in BEV** (channel-stack), then a fully-convolutional fusion network that handles spatial-misalignment between LiDAR and camera BEVs (camera BEV depth is noisy; the conv layers learn to compensate).

4. **Task heads**: each task gets its own head consuming the fused BEV — 3D detection, BEV map segmentation, with no architectural changes between tasks (key claim: task-agnostic).

## Modality handling — answer to the user's question

- **Per-modality encoders**: yes — fully separate Swin-T (camera) and PointPillars (LiDAR), no parameter sharing.
- **Where fusion happens**: BEV space, **after** view transform but **before** task heads.
- **Heads cross-attending to multiple modalities**: no — fusion is dense (channel-stack + conv), task heads see one tensor.

This validates **per-modality encoder + late BEV fusion** as the production recipe for multi-modal perception. The cross-modal cross-attention pattern (which your codebase's `QueryHead.attend_to` was designed around) is an alternative — more flexible, more expensive.

## Output decoder shape

- **Per-task heads** sharing the fused BEV.
- For map segmentation specifically: dense per-pixel multi-class output (six categories: drivable, ped crossing, walkway, stop line, carpark, divider).
- Single-shot, no Hungarian matching.

## Online vs offline

**Online** — vehicle-side perception. No temporal fusion in the published version (some follow-ups add it).

## Takeaway for this project

The two strongest design messages:

1. **Don't fuse at the point level** — preserve camera-feature density by lifting to BEV first, then fuse there. Your current codebase already does this implicitly (the ground branch is BEV-native).

2. **Per-modality encoders are the right factoring**. BEVFusion keeps Swin-T and PointPillars completely separate up to the fusion conv. Your `branches/` separation (ground / aerial / future camera) matches this exactly. Don't share encoder parameters across modalities — the SOTA gives them up.

The cross-modal **cross-attention** path (your `QueryHead.attend_to=["ground","camera"]`) is the next step *up* in flexibility but not the consensus production choice — BEVFusion-style late dense fusion is enough for most tasks.
