# HDMapNet — An Online HD Map Construction and Evaluation Framework

**Citation**: Li et al., *HDMapNet*, ICRA 2022 (arXiv:2107.06307). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2107.06307) · [Reference impl](https://github.com/Tsinghua-MARS-Lab/HDMapNet).

## What it solves

The first end-to-end HD-map construction baseline that ingests **camera images + LiDAR point clouds** and emits **vectorized map elements** (lane dividers, road boundaries, pedestrian crossings) in BEV. Establishes the evaluation protocol (Chamfer distance + IoU) the field has used since.

## Architecture

**Three-stream design** (sec 3):

1. **Camera stream**: per-image CNN backbone (EfficientNet) extracts features → an explicit IPM (inverse perspective mapping) module + an MLP "view transformer" lifts pixel features into ego-vehicle BEV. Feature concatenation across all surround cameras yields a single BEV camera tensor.

2. **LiDAR stream**: PointPillars encoder produces a 2D BEV pseudo-image at the same spatial resolution as the camera BEV.

3. **Fusion**: **late concatenation** in BEV space. The two BEV tensors are stacked along the channel dim and passed through a shared CNN decoder.

The decoder produces **three semantic heads** (sec 3.4):
- **Semantic seg**: per-pixel class (lane / boundary / crosswalk).
- **Instance embedding**: pixel embeddings for clustering individual elements.
- **Direction prediction**: per-pixel direction vector (used in vectorization post-process).

Vectorization is **deterministic post-processing** (DBSCAN clustering on instance embeddings + direction-guided polyline tracing), not learned.

## Modality handling — answer to the user's question

- **Per-modality encoders**: yes (EfficientNet for camera, PointPillars for LiDAR).
- **Where fusion happens**: late, in BEV space (channel concatenation).
- **Heads cross-attending to multiple modalities**: no — fusion is upstream of any head; the heads see one fused BEV tensor.

This is the **simplest possible** multi-modal recipe: each modality lifted to BEV independently, then concatenated. Works because BEV is a natural shared space.

## Output decoder shape

- **Three task heads** (semantic, instance embedding, direction), all dense per-pixel.
- **No DETR-style queries**, no Hungarian matching, no per-shape decoders.
- Polylines / polygons emerge from clustering + tracing post-processing.

Closer to a YOLO-style segmentation system than a query-based set-prediction system. Conceptually adjacent to your `UnifiedSegHead`.

## Online vs offline

**Online single-pass** — designed for vehicle-side perception. No multi-pass aggregation, no temporal fusion, no SLAM loop.

## Takeaway for this project

The unified-seg head you just got working **is essentially HDMapNet's recipe** (single shared dense-prediction head + deterministic post-process). The DETR-style heads are a different bet — query-based set prediction. HDMapNet's late-BEV-concat fusion is the architectural floor for multi-modal: cheap, modular, no cross-attention required. If you ever add LiDAR to your ground branch, this is the no-frills baseline to start from before reaching for cross-modal queries.
