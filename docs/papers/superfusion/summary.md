# SuperFusion — Multilevel LiDAR-Camera Fusion for Long-Range HD Map Generation

**Citation**: Dong et al., *SuperFusion*, ICRA 2024 (arXiv:2211.15656). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2211.15656).

## What it solves

The long-range failure mode of late-BEV-fusion approaches like BEVFusion / HDMapNet. Beyond ~30m, LiDAR returns are sparse (most of the rays miss) so the LiDAR BEV is mostly empty cells. Late fusion gives the model nothing to fuse there, and accuracy collapses past 50m. SuperFusion targets **up to 90m range** by fusing at three different levels.

## Architecture

**Three fusion levels** (sec 3) — the central architectural claim:

1. **Data-level fusion**: project LiDAR points into the camera image plane and concatenate the depth map with the RGB image as the camera encoder's input. Gives the camera backbone direct geometric grounding from the start.

2. **Feature-level fusion**: in the camera path, **camera features cross-attend to LiDAR features** (cross-modal cross-attention) at the encoder's intermediate layers. The LiDAR features serve as keys/values; camera features as queries. This is where camera image features get to "ask" the LiDAR side what's at this location.

3. **BEV-level fusion**: a BEV alignment module compensates for spatial misalignment between camera-lifted BEV and LiDAR BEV (camera BEV depth has noise; LiDAR BEV is metrically correct). Uses an attention map to align before channel-concatenating.

The decoder is dense per-pixel (semantic + instance + direction, like HDMapNet), then deterministic vectorization post-process.

## Modality handling — answer to the user's question

This is the paper that **most directly maps to your codebase's design intent** of `QueryHead.attend_to=["ground","camera"]`:

- **Per-modality encoders**: yes (separate camera CNN, separate LiDAR voxel net).
- **Where fusion happens**: **THREE places** — input level, intermediate features (cross-attention), BEV level.
- **Heads cross-attending to multiple modalities**: yes — the camera encoder layers themselves attend to the LiDAR features mid-stream. This is closer to "head cross-attending to multiple modalities" than BEVFusion's late-conv-only fusion.

The lesson: when one modality has structurally different failure modes than the other (LiDAR sparse at range, camera depth noisy), **a single fusion point is insufficient**. Multiple cross-attention sites let each modality compensate for the other's weaknesses where it matters.

## Output decoder shape

- Dense per-pixel heads (semantic / instance / direction), like HDMapNet.
- Polylines via clustering + tracing post-process.
- No DETR-style queries, no Hungarian matching.

## Online vs offline

**Online** — vehicle-side, single-pass.

## Takeaway for this project

If you ever extend to **camera + LiDAR**, this is the most relevant prior art for the cross-attending-head pattern your `QueryHead.attend_to` was designed for. Specifically:

- **Don't** fuse only at the BEV level (BEVFusion-style) if you care about long-range elements like distant lane lines. Fuse at the encoder feature level too.
- **Cross-modal cross-attention** in the encoder is the right primitive when one modality's features can fill in the other's gaps.
- The "data-level fusion" trick (LiDAR depth as a 4th camera channel) is **free** — no architectural change, just an extra input channel. Cheap baseline before reaching for cross-attention.

For your project's near-term plan: this validates the per-modality-encoder + cross-attending-head design for when you add camera. For now, with ground-only, the point is moot.
