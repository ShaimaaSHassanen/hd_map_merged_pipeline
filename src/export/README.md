# `export/` — HD-map format adapters

Pure transforms from `list[MapElement]` to format-specific output. Exporters never call back into branches / runner — they're terminal stages.

## Registered exporters

| Registry name | File | Output | Status |
|---|---|---|---|
| `lanelet2` | [lanelet2.py](lanelet2.py) | OSM-XML (`.osm`) | Skeleton emits all elements as nodes/ways with rich `hd_map_pipeline:*` tags. Per-type Lanelet2 mapping (lanelet, area, regulatory_element) is follow-up work. |
| `nds` | [nds.py](nds.py) | Bundle directory with JSON shards per NDS layer | Placeholder — real binary NDS encoding requires NDS-Live tooling. JSON shards round-trip the schema for now. |

## Element-type mappings

Each exporter ships a mapping table at the top of its file. Lanelet2:

| `ElementType` | Lanelet2 tag |
|---|---|
| `MARKING_LINE` | `type=line_thin` (+ `kind` tag from `attributes.kind`: `solid` / `dashed` / `stop_line`) |
| `MARKING_POLYGON` | `type=road_marking` (+ `kind` tag: `pedestrian_crossing` / `chevron` / `arrow_*`) |
| `CURB` | `type=curbstone` |
| `LANE` | `type=line_thin, subtype=lane_centerline` |
| `TRAFFIC_SIGN` | `type=traffic_sign` (+ `width`, `height`, `yaw` tags) |
| `TRAFFIC_LIGHT` | `type=traffic_light` |
| `POLE` | `type=pole` |
| `CONSTRUCTION_OBSTACLE` | `type=construction_obstacle` |
| `CONSTRUCTION_SITE` | `type=construction_zone` |

Unsupported types emit a generic `hd_map_pipeline:type=<value>` tag plus a WARN-level log.

## Coordinate handling

`MapElement.geometry` arrives in the dataset's `crs` (typically UTM, e.g. UTM32N for 3DHD or UTM39N for production). Lanelet2 wants WGS84 lat/lon — `Lanelet2Exporter` constructs a `pyproj.Transformer` once and applies it per node. NDS keeps native UTM coordinates in the placeholder JSON shards.

Configure the source CRS via `configs/export/lanelet2.yaml > source_crs` (default `EPSG:32632`). This must equal the dataset's `crs` for exported coordinates to be correct.

## Configuration

### `configs/export/lanelet2.yaml`

| Key | Default | Meaning |
|---|---|---|
| `name` | `lanelet2` | Exporter registry name |
| `source_crs` | `EPSG:32632` | CRS of incoming `MapElement.geometry` (= dataset's `crs`); projected to WGS84 at write time |
| `output_extension` | `.osm` | File extension |
| `include_attribute_tags` | `true` | Emit `hd_map_pipeline:attr:*` tags from `MapElement.attributes` |

### `configs/export/nds.yaml`

| Key | Default | Meaning |
|---|---|---|
| `name` | `nds` | Exporter registry name |
| `output_dir_extension` | `.nds` | Bundle-directory suffix |
| `schema_version` | `0.1.0` | Written into `manifest.json` |

## Adding a new exporter

Use the `exporter-author` agent. Manually:

1. Create `export/<name>.py` subclassing `ExporterBase`, register with `@register_exporter("<name>")`.
2. Define `_ELEMENT_TYPE_TO_<FORMAT>` at module top — log warnings for unsupported types instead of raising.
3. Add `configs/export/<name>.yaml` with format-specific options.
4. Add a test under `tests/export/test_<name>.py` that round-trips a synthetic element list and parses the output.
5. Add a row to the table above + the section in this README.

## Roadmap Tasks

This section tracks task-level work that lands in `export/`. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 1 — Vector-output adaptation (no bbox outputs)

Phase 1 deprecates `OrientedBox3D` for new traffic_sign / traffic_light / pole MapElements (signs become `Point3D` + `attributes.size_m` + `attributes.yaw_deg`). The exporters need updating to handle the new representation.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Lanelet2 exporter handles `Point3D` traffic signs** — read `attributes.size_m` and `attributes.yaw_deg` (set by the new vector outputs); emit `<node>` with `width`, `height`, `yaw` tags. Stop expecting `OrientedBox3D`. | ⬜ | Synthetic Point3D + attrs round-trips through Lanelet2 OSM-XML; legacy OrientedBox3D path also still works (backward compat for any leftover GT-passthrough flow) | `core/README.md` Phase 1 (`MapElement` schema), `branches/ground/README.md` Phase 1 |
| **NDS exporter same treatment** — `road.signs` layer accepts the new representation. | ⬜ | NDS bundle JSON shards reflect the new schema | None |

### Phase 3 — Lane-graph edges export

Phase 3's lane-graph decoder emits `MapElement(RELATION)` representing lane successor / merge / split edges. Lanelet2 has `relation` elements for this; NDS has `road.relations`. Verify both exporters emit them correctly.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Lane-graph round-trip** — synthetic 3-lane intersection → Lanelet2/NDS → re-parse → 3 lanes + correct successor edges. | ⬜ | Round-trip preserves edges and edge types | `fusion/README.md` Phase 3 (lane-graph decoder), `branches/README.md` Phase 3 |

### Phase 8 — OpenDRIVE export (lowest priority)

Hold until Lanelet2 + NDS are validated end-to-end on production data (Phase 6+) and the production fine-tuning loop has stabilised the predictions (Phase 7).

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`export/opendrive.py`** — subclass `ExporterBase`; emit OpenDRIVE 1.7 XML (`.xodr`). Element-type → OpenDRIVE element mapping (lanes → `<lane>`, lane markings → `<roadMark>`, signs → `<signal>`). | ⬜ | Synthetic element list produces parseable `.xodr`; CARLA `import_opendrive.py` accepts it | None (within `export/`) |
| **Element-type mapping table** at the top of the file (consistent with `lanelet2.py`, `nds.py`). | ⬜ | Table covers MARKING_LINE, MARKING_POLYGON, CURB, LANE, RELATION, TRAFFIC_SIGN, TRAFFIC_LIGHT, POLE; unsupported types warn | None |
| **`configs/export/opendrive.yaml`** — schema version, output extension, format-specific options. | ⬜ | Config loads via `OmegaConf`; runner picks up `opendrive` from `pipeline.yaml > exporters` | `pipeline/README.md` |
| **Round-trip test** — Lanelet2 export → import as OpenDRIVE → parse — geometry should be lossless modulo coord-system precision. | ⬜ | Synthetic element list survives round-trip; vertex positions agree to within `1e-6` m | None |
| **Validate in CARLA / esmini** — load the exported `.xodr` in a real industry consumer. | ⬜ | At least one industry tool accepts the file without errors | None |

### Phase 9 — Incremental-patch output (change detection)

Phase 9 introduces `MapElement.attributes.change_status` (`NEW` / `MODIFIED` / `UNCHANGED` / `REMOVED`) and `attributes.existing_id`. Exporters consume these tags to emit either a full tile or a patch that updates an existing one. See [change_detection/README.md](../change_detection/README.md) for the diff contract.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Lanelet2 incremental mode** — `export.lanelet2.incremental: true` emits OSM `<modify>` / `<delete>` / `<create>` actions keyed on `attributes.existing_id`. Status `UNCHANGED` is omitted from the patch. | ⬜ | JOSM applies the patch to the original `.osm` and produces the predicted state byte-identical modulo whitespace. Round-trip test: `original + patch == predicted_full_tile`. | `change_detection/README.md` Phase 9 |
| **NDS incremental mode** — `export.nds.incremental: true` emits per-shard override JSON (replace / delete / append per layer). | ⬜ | Synthetic existing-bundle + override applied via the placeholder loader produces the predicted shard set. | `change_detection/README.md` Phase 9 |
| **OpenDRIVE incremental fallback** — OpenDRIVE has no native patch model; `incremental: true` logs a single WARN and emits a complete `.xodr`. | ⬜ | Incremental request on `opendrive` produces a full tile + 1 WARN log line; no crash. | `change_detection/README.md` Phase 9 |
| **Inverse mappers for `existing_map_loader`** — the per-format `_ELEMENT_TYPE_TO_*` tables become bidirectional. Add `_*_TO_ELEMENT_TYPE` helpers Lanelet2/NDS reuse for parsing. | ⬜ | Synthetic Lanelet2 written by `Lanelet2Exporter` round-trips back to the original `MapElement` list via `existing_map_loader` (geometry preserved modulo CRS precision). | `change_detection/README.md` Phase 9 |
| **`incremental` config validation** — runner asserts `incremental: true` requires `change_detection.existing_map_path` to be non-null. | ⬜ | Mismatched config raises a clear error at startup, not mid-export. | `pipeline/README.md` Phase 9 |
