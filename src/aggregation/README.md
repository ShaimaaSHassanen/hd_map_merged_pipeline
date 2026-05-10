# `src/aggregation/` — multi-frame raster aggregation

Fuse per-sample dense predictions into a globally coherent HD map.

## What this solves

Per-sample inference produces independent predictions for each sample. Adjacent vehicle
frames cover overlapping ground, so the same real-world lane gets predicted N times —
once per frame — and each prediction lands in `queue.jsonl` / `hd_map.osm` as a separate
`MapElement`. The visible result: parallel duplicates of every lane, fragmented at
sample boundaries.

This package fuses those overlapping per-sample masks in a shared UTM raster, then
re-extracts a single coherent polyline per real-world feature.

## Where this fits in the pipeline

```
per-sample inference  →  per-sample MapElements  →  ┐
                                                    ├──> RasterAccumulator (per-tile UTM raster)
       (each head's `forward_dense`)  ──────────────┘                ↓
                                                       extract_polylines_from_tile (per tile)
                                                                     ↓
                                                       stitch_across_tile_boundaries
                                                                     ↓
                                                       cleanup (dedup / smooth / length / curvature / shape)
                                                                     ↓
                                          aggregated MapElements → ConfidenceRouter → exporters
```

When `aggregation.enabled: false` (legacy default), the per-sample path runs end-to-end
and the aggregation pass is skipped. When `enabled: true`, per-sample MapElements
become intermediate state — only the aggregated output reaches the queue / OSM. Set
`aggregation.emit_per_sample: true` to keep both for debugging.

## Module map

| File | Role |
|---|---|
| [`tile_grid.py`](tile_grid.py) | `TileGrid` + `TileIndex` — UTM-grid arithmetic. `from_utm_extent` snaps the origin to a multiple of `tile_size_m` for cross-run reproducibility. `tiles_touching_extent` includes neighbours via the halo. |
| [`accumulator.py`](accumulator.py) | `RasterAccumulator` — splat per-sample BEV masks into per-class per-tile rasters via `cv2.warpAffine`. Aggregation is `np.maximum` per cell (robust to per-frame underconfidence). |
| [`extractor.py`](extractor.py) | `extract_polylines_from_tile` — optional morphological closing (`morph_close_kernel_px`) on the binary mask to bridge sub-kernel-size gaps between parallel detections of the same element, then skeletonize, split at branch points (skeleton pixels with > 2 neighbours), walk each connected component into an ordered polyline; emit polygons via `cv2.findContours` for area-shaped kinds. |
| [`stitcher.py`](stitcher.py) | `stitch_across_tile_boundaries` — greedy iterative endpoint matching. Tries all four orientations of each pair (head/tail × reverse/no-reverse), keeps the closest match within `stitch_distance_m` and `heading_dot_min` tangent alignment. |
| [`cleanup.py`](cleanup.py) | Geometric-prior post-processing applied after stitching. `merge_overlapping_polylines` (one-sided coverage-fraction dedup that handles asymmetric duplicates), `smooth_polylines` (moving-average; endpoints preserved), `filter_by_length` (per-`kind` minimum arc length), `filter_by_curvature` (max inter-segment turn angle), `filter_polygons_by_shape` (per-`kind` area range + convex-hull-area / polygon-area degeneracy guard). All five are pure `list[MapElement] → list[MapElement]`; per-kind defaults live in `DEFAULT_MIN_LENGTH_M` / `DEFAULT_POLYGON_AREA_RANGE_M2`. |

## Tile grid + halo design

Every tile owns a square **core region** (its exclusive output area) plus a square halo
extension on all four sides (`halo_m` on each side, default 10m). Adjacent tiles overlap
in their halo regions; polylines from one tile's halo and the neighbour's halo describe
the same real-world element observed from each side of the boundary, and the stitcher
matches them.

Without halos, a polyline crossing a tile boundary fragments at the boundary — both
tiles' skeletonizations cut off exactly there, with no way to know they should be
merged. Halos provide the non-zero-width matching region the stitcher needs.

Halo size guidance:
- Must be > **half the maximum element width** (lanes ~3.5m → 5m halo minimum).
- Must be > the **maximum polyline curvature radius / 2** (a curving lane needs enough
  halo to confirm the curve continues into the next tile).
- For wider elements (roundabouts ~30m), bump to 30-50m.

## Memory

At full BEV resolution (5cm/px, 17 classes), one `100m × 100m + 10m halo` tile is
`120m × 120m × 17 × 4 bytes ≈ 235 MB`. Active tiles are kept in a dict on the
`RasterAccumulator`, lazy-allocated on first write — only *covered* tiles cost memory.

For Corniche (~5km of road, ~150k m² of road area), the active set is ~4 GB total —
fits in RAM on a 16GB+ machine. For 300km, expect ~250 GB; the runner should add a
streaming flush-to-disk pass (TODO; not in the current implementation).

## Required head contract

Heads expose dense predictions via `forward_dense(features_per_branch, sample) ->
dict[class_name, (H_bev, W_bev) float]`. Heads without this method are silently
skipped by the aggregator — they can still emit per-sample `MapElement`s through the
normal `forward_inference` path. The unified-seg head is the only built-in dense head
(see [src/heads/unified_seg.py](../heads/unified_seg.py)).

## Output `MapElement` conventions

Aggregated elements carry:
- `source.head = "aggregated_<class>"` — distinguishes them from per-sample
  predictions in the OSM tags / queue.jsonl.
- `attributes["aggregated"] = True` — quick filter for downstream consumers.
- `attributes["stitched"] = True` — if the element was created by joining two
  cross-tile polylines.
- `confidence` — mean of contributing raster cells (clamped to `[0, 1]`).

No new `ElementType` values; no new `MapElement` schema fields. Aggregated elements
flow through the existing `ConfidenceRouter` + exporters unchanged.

## Where this design comes from

Documented in [docs/papers/](../../docs/papers/):

- **CSMapping** (Dec 2025) — explicitly uses a "hashed voxel observation map with
  per-class counts incremented along traversed voxels" — the same primitive at
  production scale.
- **MapTracker** (ECCV 2024 Oral) — dual raster + vector representation memory bank.
  Validates that raster aggregation is the right substrate even for SOTA learned
  approaches.
- **THMA** (Tencent's production HD map system) — multi-trajectory raster aggregation
  with cross-tile stitching. The pattern this module implements.

For the architectural reasoning behind raster vs polyline aggregation, see the
discussion in `docs/papers/` summaries.

## Roadmap Tasks

### Phase 2 — Corniche pilot (current)

- [x] `TileGrid` + halo arithmetic.
- [x] `RasterAccumulator` with `cv2.warpAffine`-based BEV → tile splatting.
- [x] `extract_polylines_from_tile` with branch-point splitting.
- [x] `stitch_across_tile_boundaries` greedy iterative pairing.
- [x] Runner integration via `aggregation:` block in `pipeline.yaml`.
- [ ] **End-to-end smoke on Corniche**: enable aggregation, re-run inference, verify
      OSM has one polyline per real-world lane (no parallel duplicates).
- [ ] **Visualizer support** — `scripts/visualize_inference.py` should distinguish
      aggregated MapElements from per-sample (e.g. solid line vs dashed) when both are
      present. Today's visualizer treats them identically.

### Phase 4 — 300km scaling

- [ ] **Streaming flush-to-disk**: process samples in spatial-locality order, flush
      each tile to disk when no further samples will write into it (LRU eviction by
      tile-write recency). Required when total raster size exceeds RAM.
- [ ] **Polygon dedup across tiles** — closed shapes contour-found in both adjacent
      tiles' processing regions need IoU-based dedup (the polyline stitcher doesn't
      apply).
- [ ] **Direction-aware merging** — encode polyline tangent direction in the matcher
      so opposite-direction lanes within `halo_m` of each other don't merge.

### Phase 5 — West Bay (architecture refactor)

- [ ] **Per-class halo sizing** — wider elements (roundabouts) need bigger halos than
      lanes; per-class config knob.
- [ ] **Topology RELATION extraction** — endpoint pairing across tile-boundary segments
      to derive `ElementType.RELATION` edges (today they're dropped; only LANE
      polylines survive).
