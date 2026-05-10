# `change_detection/` — diff predictions vs existing HD map (Phase 7)

> **Status: spec stub — no source files yet.** This package lands in Phase 7 of the [root README Roadmap](../../README.md#roadmap). The README documents the design contract so the rest of the pipeline (`pipeline/`, `export/`) can be wired against it incrementally.

The pipeline can either **construct** a brand-new HD map tile from scratch, or **update** an existing tile by emitting only the deltas. This module owns the diff: given high-confidence predictions for a tile and an optional existing-map reference, classify every element as `NEW` / `MODIFIED` / `UNCHANGED` / `REMOVED` and tag it for the exporters.

When no existing map is supplied, every prediction is `NEW` and the stage is a pass-through — the runner's behaviour collapses to the pre-change-detection full-tile output.

## Pipeline placement

```
…confidence routing…
   │
   ▼ (high-confidence elements only)
change_detection
   │   ◀───── existing HD map (optional, tile-scoped)
   ▼
exporters (full tile OR incremental patch)
```

Low-confidence elements bypass change detection entirely — they go straight to the human-review queue (their `change_status` is undefined; review tooling treats them as candidate `NEW`).

## Module layout (planned)

| File | Purpose |
|---|---|
| `existing_map_loader.py` | Parse Lanelet2 `.osm` / NDS bundle into `list[MapElement]` tile-scoped to a UTM bbox. Reuses the per-format mapping tables from `export/` in reverse. |
| `diff.py` | Per-element-type spatial matching (Hungarian assignment by distance / IoU); emits `(prediction, existing) → status` decisions. |
| `merger.py` | Build the output `list[MapElement]` with `attributes.change_status` and `attributes.existing_id` (the source map's element ID, for `MODIFIED` / `UNCHANGED` / `REMOVED`). |
| `runner.py` | Single entry point `detect_changes(predictions, existing_map_path | None, cfg) -> list[MapElement]`. Stateless. The pipeline runner calls this between confidence routing and export. |

## Element classification

Each prediction-vs-existing matching produces one of:

| Status | Geometry source | Exporter behaviour |
|---|---|---|
| `NEW` | prediction | emit as a fresh element with a new ID |
| `MODIFIED` | prediction | emit as an update to the matching existing element's ID |
| `UNCHANGED` | existing (predicted match within tolerance) | omit from patch (no-op) or echo unchanged in full-tile mode |
| `REMOVED` | existing (no prediction match in detected region) | emit a delete on the existing element's ID — only when the predictor has high confidence the region was *covered* but the element wasn't found (avoid false-removes from out-of-FOV) |

`REMOVED` is the dangerous one. Default policy: `change_detection.allow_removals: false`. Removals are surfaced for human review rather than auto-applied.

## Per-type matching rules

Diff thresholds live in `configs/change_detection.yaml`. Defaults:

| Element type | Match metric | Match threshold | Geometry-equal threshold (UNCHANGED vs MODIFIED) |
|---|---|---|---|
| `MARKING_LINE` | endpoint distance + Hausdorff distance | `< 1.0 m` endpoints; `< 0.5 m` Hausdorff | both predicted & existing within `0.1 m` Hausdorff |
| `MARKING_POLYGON` | centroid distance + IoU | `IoU > 0.5` | `IoU > 0.95` |
| `CURB` | same as `MARKING_LINE` | same | same |
| `LANE` | centerline Hausdorff | `< 0.5 m` | `< 0.1 m` |
| `TRAFFIC_SIGN` / `TRAFFIC_LIGHT` / `POLE` | 3D point distance + attribute equality (kind, size, yaw) | `< 1.0 m` | `< 0.1 m` AND attributes equal modulo tolerance |
| `RELATION` | endpoint pair match (predecessor lane + successor lane) | exact match on lane IDs | n/a — relation has no geometry |

Per-type rules live in `diff.py`'s dispatch; each takes `(prediction, existing) -> MatchScore` and returns `None` if the pair shouldn't match.

## Configuration — `configs/change_detection.yaml`

| Key | Default | Meaning |
|---|---|---|
| `existing_map_path` | `null` | Path to existing Lanelet2 `.osm` or NDS bundle. `null` disables change detection (every element is `NEW`). |
| `existing_map_format` | `lanelet2` | `lanelet2` / `nds`. Selects the loader. |
| `tile_bbox_padding_m` | `5.0` | Pad the prediction-tile bbox by this amount when querying the existing map (handles boundary elements). |
| `allow_removals` | `false` | If `false`, `REMOVED` candidates are routed to the review queue instead of being emitted as deletes. |
| `match_thresholds` | (see table above) | Per-element-type match + equality thresholds. |

## Configuration — `pipeline.yaml > change_detection`

```yaml
change_detection:
  existing_map_path: ${oc.env:HD_MAP_EXISTING_PATH,null}
  existing_map_format: lanelet2
  allow_removals: false
```

When `existing_map_path` is `null`, the runner skips loading and tags every element `change_status=NEW`.

## Exporter contract

Exporters consume `list[MapElement]` where each element carries:
- `attributes.change_status: "NEW" | "MODIFIED" | "UNCHANGED" | "REMOVED"`
- `attributes.existing_id: str | None` — original element ID in the existing map (set when status ≠ NEW)

Per-format incremental output:

| Format | Patch mode | Full-tile mode |
|---|---|---|
| `lanelet2` | `<modify>` / `<delete>` / `<create>` actions on existing OSM IDs (JOSM patch format) | every element written fresh |
| `nds` | shard-level overrides (replace / delete / append per layer) | every shard rewritten |
| `opendrive` | not supported — falls back to full-tile output and emits a WARN log | every element written fresh |

Exporters select between modes via `export.<name>.incremental: true | false` in their YAML. `incremental: true` requires `change_detection.existing_map_path` to be non-null; the combination is validated at runner startup.

## Roadmap Tasks

This section tracks task-level work that lands in `change_detection/`. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 7 — HD map change detection + incremental updates

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`existing_map_loader.py`** — parse a Lanelet2 `.osm` (and an NDS bundle) into `list[MapElement]` tile-scoped to a UTM bbox. Inverse of the per-format mapping tables in `export/`. | ⬜ | Synthetic Lanelet2 file written by `Lanelet2Exporter` round-trips back to the original `MapElement` list (modulo coord-system precision). NDS bundle round-trips through the JSON-shard placeholder. | `export/README.md` (mapping tables) |
| **`diff.py`** — per-element-type Hungarian matching producing `(pred, existing, status)` triples. Per-type metric dispatch (polyline Hausdorff, polygon IoU, point + attrs distance). | ⬜ | Unit test: synthetic 4-element scenario (1 unchanged, 1 shifted, 1 removed, 1 added) → all 4 statuses correctly assigned. | `core/element_types.py` |
| **`merger.py` + `runner.detect_changes`** — emit `list[MapElement]` with `attributes.change_status` and `attributes.existing_id`. Stateless single entry point. | ⬜ | Calling `detect_changes(predictions, None, cfg)` returns predictions verbatim with `change_status="NEW"`. Calling with an existing map produces a tagged list. | None |
| **Removal-safety policy** — `allow_removals: false` routes `REMOVED` candidates to the review queue instead of emitting deletes. | ⬜ | Test: existing element with no prediction match → review-queue entry tagged `kind=removal_candidate`; export emits no delete. | `review/README.md` |
| **`configs/change_detection.yaml`** — defaults documented above; loadable via OmegaConf. | ⬜ | `build_runner_from_config` accepts the new `change_detection` block; absence falls through to "every element is NEW". | `pipeline/README.md` Phase 7 |
| **Pipeline runner stage** — between confidence-high-conf branch and exporters; tile-aware aggregation (per-sample predictions → per-tile element list before diffing). | ⬜ | New `runner.run_change_detection_stage(elements, cfg)` exists; integration test runs full inference → change-detection → Lanelet2 patch on synthetic data. | `pipeline/README.md` Phase 7 |
| **Lanelet2 incremental output** — `<modify>` / `<delete>` / `<create>` actions on existing OSM IDs in JOSM patch format. | ⬜ | Patch applied to the original `.osm` in JOSM produces the predicted state byte-identical (modulo whitespace). | `export/README.md` Phase 7 |
| **NDS incremental output** — shard-level replace/delete/append per layer. | ⬜ | Bundle override JSON applied via the placeholder loader produces the predicted shard set. | `export/README.md` Phase 7 |
| **OpenDRIVE fallback** — incremental request emits WARN, falls back to full-tile output. | ⬜ | `incremental: true` + `opendrive` exporter logs a single WARN and emits a complete `.xodr`. | `export/README.md` Phase 6 (OpenDRIVE exporter must land first) |
| **End-to-end integration test** — synthetic existing map + synthetic predictions covering all 4 statuses → Lanelet2 patch reflects each category. | ⬜ | `tests/change_detection/test_end_to_end.py` green. | None |
