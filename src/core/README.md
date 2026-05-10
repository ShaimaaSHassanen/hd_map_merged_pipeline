# `core/` — canonical types and registries

Framework-level abstractions that everything else depends on. **No ML, no IO, no I/O side effects.**

## Schemas

| Type | File | Purpose |
|---|---|---|
| `ElementType` | [element_types.py](element_types.py) | Closed enum of every element the pipeline knows about. New types must be added here first. |
| `RelationType` | [element_types.py](element_types.py) | Sub-class enum for `ElementType.RELATION` (`SUCCESSOR` / `MERGE` / `SPLIT`). Stored in `MapElement.attributes["relation_type"]`. |
| `Geometry` (`Point3D` / `Polyline3D` / `Polygon3D` / `OrientedBox3D`) | [geometry.py](geometry.py) | The geometric payload of a `MapElement`. Carries a `frame` (`utm`, `wgs84`, or `vrf`). |
| `MapElement` | [element.py](element.py) | The canonical element type that flows through branches → fusion → confidence → export. |
| `SourceInfo` | [element.py](element.py) | Provenance: which branch + head, which sample. |
| `UnifiedDescriptor` | [descriptor.py](descriptor.py) | THMA Eq. (1) wrapper — list of `MapElement`s plus the `(s_i, V_i)` activation/descriptor matrix. |
| `ConfidenceScore` / `ThresholdConfig` | [confidence.py](confidence.py) | Normalized scores and per-class (with per-shape fallback) routing thresholds. |
| `BBox2D` / `CropExtent3D` | [geometry.py](geometry.py) | Geometric helpers for region queries and VRF crops (defaults match 3DHDNet §III-C). |
| `unique_vertex_count(xy, *, tol)` | [geometry.py](geometry.py) | Count distinct `(x, y)` rows under a `tol`-spaced snap. Callers gate degenerate-polygon construction on `unique_vertex_count(xy) >= 3` since shapely's `Polygon` linearring needs ≥3 unique vertices — used by the unified-seg head's `contour_to_polygons` (pixel-tol `1.0`) and the polygon-IoU metric (UTM-tol `1e-6`). |
| `arc_length_xy(pts)` | [geometry.py](geometry.py) | Total xy-projected arc length of a polyline (`(N, 2+)` input). Canonical implementation; consumed by GT target builders, the aggregation cleanup pass, and per-class metrics. |
| `polygon_area_xy(pts)` | [geometry.py](geometry.py) | Unsigned shoelace area over the xy projection (`(N, 2+)` input). Used by polygon-IoU metric setup and the cleanup pass's per-`kind` area-range filter. |
| `polyline_chamfer_xy(a, b)` | [geometry.py](geometry.py) | Symmetric mean-min Chamfer distance between two polylines' xy projections. Used by per-class detection metrics and the aggregator's near-parallel-duplicate dedup. |
| `resample_by_arc_length(pts, *, num_points=None, step=None, closed=False)` | [geometry.py](geometry.py) | Arc-length-uniform resampling. Specify exactly one of `num_points` (count-based, used by GT target builders) or `step` (metric-based, used by the cleanup pass + cross-tile stitching). Preserves input dimensionality. |
| `utm_to_vrf` / `vrf_to_utm` / `utm_to_bev_pixel` / `bev_pixel_to_utm` | [vrf.py](vrf.py) | UTM ↔ VRF rotate-translate plus the composed UTM ↔ BEV-pixel helpers. The pixel helpers replace the inlined "UTM → VRF → pixel" / "pixel → VRF → UTM" two-step idiom; used by GT rasterization, head inference, the visualizer overlay, and the [aggregation extractor](../aggregation/README.md). |
| `CLASS_TO_KIND` / `CLASS_TO_ELEMENT_TYPE` / `make_seg_map_element` | [class_taxonomy.py](class_taxonomy.py) | Single-source-of-truth taxonomy for the segmentation pipeline: per-class `"polyline"` / `"polygon"` shape, per-class `ElementType`, and the constructor that emits the canonical `MapElement` shape (attributes, source-info convention). Imported by both [`UnifiedSegHead`](../heads/unified_seg.py) and [`aggregation.extractor`](../aggregation/extractor.py) so per-sample and aggregated outputs stay shape-consistent. |

`MapElement` is sacrosanct — every branch head emits it, every exporter consumes it. Schema changes should go through the `schema-keeper` agent.

## Config composition

[config.py](config.py) — composable YAML loader for the per-component config layout under `configs/`.

| Symbol | Purpose |
|---|---|
| `load_config(path)` | Load a YAML, recursively resolve `includes:`, return a plain `dict`. Files merge left-to-right via `OmegaConf.merge`; the including file's keys override every include. The `includes:` key is stripped from the result. `${oc.env:...}` interpolations resolve at the end. ~50-line subset of Hydra composition — by design |
| `as_bool(v)` | Coerce a config value to `bool` with case-insensitive truthy/falsy spellings. Native `bool` passes through; strings (every `${oc.env:...}` interpolation produces a string) match against `"true"/"1"/"yes"/"on"` vs `"false"/"0"/"no"/"off"/""`. Defends against the `bool("false") == True` footgun |

Used by every train script (`scripts/train_ground.py`, `scripts/train_aerial.py`) and `scripts/run_inference.py` (which reads `configs/pipeline.yaml`'s `includes:` block).

## Registries

[registry.py](registry.py) exposes four decorators and a read-side accessor:

```python
from core import register_branch, register_head, register_dataset, register_exporter, registry

@register_head("ground_2_5d:marking_line_detector")
class MarkingLineDetector(GroundHead):
    ...

# Later, the runner:
HeadCls = registry.get_head("ground_2_5d:marking_line_detector")
```

The runner consumes registry names from config — never import head/branch/dataset/exporter classes directly into orchestration code.

## Conventions

- `MapElement.attributes` is the escape hatch for type-specific fields (sign `cls`, marking `color`, …). Don't add typed fields to `MapElement` itself unless every element type uses them.
- Geometries are immutable (`frozen=True`). Updates produce new instances.
- Use `MapElement.with_confidence(new_value)` for routing — it preserves identity (`element_id`) so the review loop can match elements back.
- `ElementType` values are lowercase snake_case strings; serialization uses the string value.

## ElementType taxonomy

`ElementType` values are **geometry-shape umbrellas**, not fine-grained class names. Sub-class info lives in `MapElement.attributes.kind`:

| ElementType | Shape | Source files / examples | `kind` values |
|---|---|---|---|
| `MARKING_LINE` | polyline | `Markings_Line.json` (+ `stop_line` polygons converted to centerlines) | `solid`, `dashed`, `stop_line`, … |
| `MARKING_POLYGON` | polygon | `Markings_Polygon_*.json` | `pedestrian_crossing`, `chevron`, `arrow_left`, …, `arrow_left_right`, `negation`, `symbol`, `text` |
| `CURB` | polyline | `Curbs.json` | (kind unset; `attributes.cls` carries `high_curb` / `low_curb`) |
| `LANE` | polyline | `Lanes_Ordinary.json` / `Lanes_Temporary.json` (loader); also emitted by the `road_topology` head as inferred centerlines | n/a |
| `TRAFFIC_SIGN` / `TRAFFIC_LIGHT` | oriented box | `Signs.json` / `Lights.json` | sign class string in `attributes.cls` |
| `POLE` | point | `Poles.json` | n/a |
| `CONSTRUCTION_OBSTACLE` / `CONSTRUCTION_SITE` | point/line/polygon | `CS_Obstacles_*.json` / `Construction_Sites.json` | n/a |
| `RELATION` | polyline (when spatially grounded) or degenerate point | `Relations.json` (sign↔lane, light↔lane), plus lane-topology edges synthesized from `Lanes_*.json` connectivity (`loaders.hd_map._derive_lane_topology_relations`); also emitted by `road_topology` head | `attributes.relation_type` ∈ `RelationType` (`successor`, `merge`, `split`) for lane-topology edges; `attributes.endpoints_utm` for the per-edge metric |

Per-class confidence thresholds in `configs/pipeline.yaml` are keyed by `kind` first, falling back to `element_type.value`. See [confidence/README.md](../confidence/README.md).

## Adding a new element type or class

1. **New `kind` (most common)**: just add a default threshold under `configs/pipeline.yaml > confidence.thresholds`. Heads emit `MapElement(element_type=<umbrella>, attributes={"kind": "<new_class>"})`. For per-class fine-tuning, see `PerClassClassifier` in [heads/_classifier.py](../heads/_classifier.py) and `QueryHead.freeze_all_except_class` in [branches/base.py](../branches/base.py).
2. **New `ElementType` (rare)**: add the variant to [element_types.py](element_types.py), update `GROUND_TYPES` / `AERIAL_TYPES`, add a default threshold, update relevant exporter mapping tables.
3. **New on-disk class name from a different dataset**: add the mapping to that dataset's taxonomy module under [loaders/taxonomies/](../loaders/taxonomies/) — see [loaders/README.md](../loaders/README.md#per-dataset-taxonomy).
4. Have the `schema-keeper` agent map dependents before merging.

## Roadmap Tasks

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 3 — Canonical map-schema superset

The internal `MapElement` / `ElementType` schema must be a strict *superset* of every output format the pipeline supports (Lanelet2 + Autoware extensions, NDS, OpenDRIVE — see [export/README.md](../export/README.md) for the format list). Once the superset is locked in, every exporter is a deterministic projection from the superset onto its format-specific subset; adding a new format never requires re-shaping `MapElement`. This work is the **prerequisite** for the vector-decoder work in [branches/ground/README.md](../branches/ground/README.md) Phase 3 — decoders must emit superset-compliant outputs from day one.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Apply the schema delta from `docs/standards/schema_delta.md`** — driven by the standards survey + superset doc + `schema-keeper` consultation that lives in [export/README.md](../export/README.md) Phase 3. Touches `MapElement.attributes` shape, possibly new `ElementType` enum values for Autoware-specific regulatory elements, possibly new sub-schemas (e.g. `RegulatoryElement` data class). | ⬜ | Schema-keeper report committed; every new field has a serialization round-trip test under `tests/core/`; existing exporter / loader tests still pass | `export/README.md` Phase 3 (the survey + superset doc that drives this delta), every exporter, every loader |
| **Update `loaders/taxonomies/` for any new ElementType** — taxonomy modules need to map dataset-specific class names onto the new enum values. 3DHD CityScenes is the only dataset today; per-dataset taxonomy tables stay isolated. | ⬜ | `tests/loaders/test_taxonomy_completeness.py` (or equivalent) covers every new enum value; missing mappings fail loudly | `loaders/README.md` |
| **Update `confidence` threshold defaults** — any new `kind` or `ElementType` from the superset gets a sensible default threshold in `configs/pipeline.yaml`. | ⬜ | Default thresholds documented in `confidence/README.md`; per-class fallback chain unchanged | `confidence/README.md` |
