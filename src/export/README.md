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
