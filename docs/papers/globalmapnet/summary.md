# GlobalMapNet — Online Framework for Vectorized Global HD Map Construction

**Citation**: Shi et al., *GlobalMapNet: An Online Framework for Vectorized Global HD Map Construction*, 2024 (arXiv:2409.10063). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2409.10063).

## What it is

A **global-map maintenance framework** built on top of any per-frame online vectorized mapper (MapTR, MapTRv2, etc.). The per-frame mapper produces a *local* vector map for the current ego frame; GlobalMapNet's contribution is **stitching these local maps into a globally-consistent persistent map** across multiple traversals of the same area.

Despite being framed as "online," the global-map maintenance ideas (multi-pass aggregation, NMS across passes, historical fusion) are **directly applicable to offline batch processing** — which is what we want.

## Three components (sec 3)

### 1. GlobalMapBuilder — multi-pass element matching + merging

For each new local prediction, match its elements against the existing global map using **spatial proximity + class agreement**. Three outcomes per element:
- **MATCH**: same element seen in a prior pass; merge with the existing entry (averaging vertex positions or selecting best-confidence).
- **NEW**: no match found; add as a new global element.
- **OUTLIER**: low-confidence and no match; discard.

This is the offline equivalent of "make a final HD map from N observations of the same area."

### 2. Map NMS — element-level non-maximum suppression

Because the same physical element (e.g., one curb) shows up in N predictions across N passes, naive concatenation produces N copies. Map NMS suppresses duplicates by:
- Computing pairwise IoU / distance between elements of the same class.
- Keeping the highest-confidence representative; suppressing the rest.

This is **directly equivalent to the project's `fusion/deduplication.py`** — except element-level (not point-level) and across passes (not within a single sample).

### 3. GlobalMapFusion — historical context for current prediction

When predicting a local map at time `t`, condition the model on the global map's elements that intersect the current FOV. This gives the model "I've seen this curb before; use it as a prior" — improving consistency.

For our use case: at offline batch time, can prime each per-pose prediction with the elements visible from the *prior* drives through the same area.

## Reported results

- Datasets: nuScenes + Argoverse2.
- Metrics: standard mAP at thresholds (0.5, 1.0, 1.5 m).
- GlobalMapNet on top of MapTRv2 backbone: meaningful consistency gains over single-pass MapTRv2.
- Ablation: each of GlobalMapBuilder / Map NMS / GlobalMapFusion contributes; all three together is best.

## Relevance to this project

**Highly relevant for our offline + max-detail use case** — but as a **post-processing layer on top of MapTR-class per-frame outputs**, not as a replacement for the per-frame head architecture.

How it fits:

1. **Per-frame head**: MapTR-class (the implementation we've been planning).
2. **Across-frame aggregation**: GlobalMapNet's GlobalMapBuilder + Map NMS (a new module — likely lives in `src/fusion/` next to the existing per-sample dedup).
3. **Optional historical conditioning**: GlobalMapFusion (Phase X+1; requires running multi-pass and feeding prior outputs back in).

For multi-pass offline pipelines (drive the same area many times → produce ONE final map), GlobalMapNet's stitching framework is the right design. Conveniently, it doesn't dictate the per-frame backbone — anything outputting `MapElement`-shaped predictions works.

## What we do NOT need from GlobalMapNet

The "online" parts (low-latency global-map updates, real-time visibility-FOV computation) are irrelevant offline. We can do all aggregation in batch after every per-frame inference completes.

## Phase-X integration sketch

```
For each pose in the run:
    sample = dataset[pose]
    per_pose_elements = per_pose_runner.run(sample)   # MapTR-class head
    global_builder.absorb(per_pose_elements, pose)    # GlobalMapBuilder

global_map = global_builder.finalize()                # Map NMS + final cleanup
exporter.export(global_map, "outputs/run_xxx/")
```

This is essentially what the project's current `runner.run()` does at the per-sample level, just extended across multiple poses with element-level matching.

## Bottom line

**MapTR-class per-frame architecture remains the right foundation.** GlobalMapNet extensions slot in as `src/fusion/global_map.py` once the per-frame heads are producing useful outputs — they have no architectural conflict with what we're building.
