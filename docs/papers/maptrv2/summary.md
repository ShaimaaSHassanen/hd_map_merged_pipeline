# MapTRv2 — End-to-End Framework for Online Vectorized HD Map Construction

**Citation**: Liao et al. (HUST), *MapTRv2*, IJCV 2024 (arXiv:2308.05736). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2308.05736) · [Reference impl](https://github.com/hustvl/MapTR/tree/maptrv2).

## What it solves

Successor to MapTR (which is already in this repo). Three things MapTR left on the table:
1. Slow convergence — the original needed 110 epochs.
2. Single-modal only — no LiDAR / multi-modal input.
3. Single-task — only emits map elements, no auxiliary 3D-detection signal to share.

## Architecture deltas vs MapTR

1. **Decoupled self-attention** in the decoder (sec 3.3) — instead of one self-attention over `(num_instances × num_points)` queries, split into instance-level and point-level self-attention. Reduces compute and improves convergence.

2. **One-to-many matching for map elements** (sec 3.4) — borrowed from H-DETR / DN-DETR. Auxiliary head with `K=1` matching ratio set to ~6 instances-per-GT. Doesn't change the inference set; just denser supervision during training.

3. **Auxiliary dense prediction loss** (sec 3.5) — alongside the vectorized output, a dense per-pixel BEV segmentation head supervises the encoder. Keeps the BEV features grounded in pixel-space.

4. **Multi-modal extension** (sec 3.6) — adds a LiDAR pillar branch. Fusion is **early at the BEV level**: camera BEV (LSS-lifted) and LiDAR BEV are channel-concatenated, then a single fusion conv produces the unified BEV that the decoder queries cross-attend to. Same recipe as BEVFusion.

## Modality handling — answer to the user's question

- **Per-modality encoders**: yes — ResNet/Swin for camera, SECOND/PointPillars for LiDAR.
- **Where fusion happens**: BEV space, before the decoder. Decoder cross-attention sees a single fused BEV memory.
- **Heads cross-attending to multiple modalities**: no — there's only one head (the map decoder) and it attends to one fused BEV tensor.

Same fusion philosophy as BEVFusion, applied to vectorized HD-map output instead of dense segmentation.

## Output decoder shape

- **One unified DETR-style decoder** with hierarchical (instance × point) queries.
- Permutation-equivalent set-prediction loss (your codebase's `losses_perm.py` is modeled on this).
- One output set, three element classes (boundary / divider / pedestrian crossing), no per-class subheads.
- `num_instances = 50`, `num_points_per_instance = 20` typically.

This is **opposite** to your codebase's per-element-type head split (`head:curb`, `head:marking_line`, `head:marking_polygon`). MapTRv2 puts everything through one decoder with class-conditional queries.

## Online vs offline

**Online** — single-pass on-vehicle inference. No temporal aggregation.

## Takeaway for this project

Two architecturally interesting choices to consider:

1. **One decoder, many classes** vs **N per-element-type heads**. MapTRv2's monolithic decoder shares feature representations across element types — useful when classes are visually similar (lane divider vs road boundary). Your per-element-type split makes sense when the geometries are wildly different (polygon arrows vs polyline curbs vs relation edges) but costs you the cross-class transfer learning. Worth testing both shapes on your dataset.

2. **Auxiliary dense BEV-seg head** is free convergence — exactly the same shape as your `UnifiedSegHead`. You could keep `UnifiedSegHead` enabled as the auxiliary supervision for the DETR heads (don't export from it; export only from the per-element heads).
