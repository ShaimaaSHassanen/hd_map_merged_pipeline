# `fusion/` — combine branch outputs into a unified descriptor

Two stages:

1. **`build_unified_descriptor`** ([descriptor_fusion.py](descriptor_fusion.py)) — concatenate per-branch element lists into a single `UnifiedDescriptor` (THMA Eq. 1).
2. **`deduplicate_across_branches`** ([deduplication.py](deduplication.py)) — drop elements detected by both branches (e.g. low signs near the ground-aerial boundary), keeping the higher-confidence one.

## Dedup rules

Element-type-grouped greedy NMS by confidence:
- For each `ElementType`, sort by confidence desc.
- For each candidate, drop if any already-accepted element of the same type is within `distance_threshold_m` (default 0.5 m) of the candidate's representative point.
- Representative point: `Point3D.xyz` for points, `OrientedBox3D.center` for boxes, polyline/polygon centroid for line/polygon geometries.

This is intentionally simple. If a type benefits from a richer rule (e.g. polyline IoU for lane markings), add it as a per-type branch in `_close_enough` and document here.

## Configuration — `configs/pipeline.yaml > fusion`

| Key | Default | Meaning |
|---|---|---|
| `distance_threshold_m` | `0.5` | Same-type elements within this radius (representative-point distance) are deduped — only the higher-confidence one is kept |

```yaml
fusion:
  distance_threshold_m: 0.5
```

## What's wired today

Both stages are functional with the simple distance-based dedup. The simple rule is sufficient for the foundation smoke test and most aerial elements. Per-type refinements can be added when specific heads' outputs warrant it.
