# `loaders/` — native readers for the on-disk dataset format

All on-disk formats from 3DHD CityScenes (and our compatible production format) are implemented natively in this directory. **No dependency on the external 3dhd_devkit.**

## Modules

| File | Reads | Returns |
|---|---|---|
| [pointcloud_tile.py](pointcloud_tile.py) | `HD_PointCloud_Tiles/HH_NNN.bin` | `dict[str, np.ndarray]` (`x, y, z, intensity, is_ground`) |
| [tile_index.py](tile_index.py) | `HD_Map_MetaData/HDPC_TileDefinition.json` | `TileIndex` (planar-point → tile name lookup via STRtree) |
| [hd_map.py](hd_map.py) | `HD_Map/*.json` (16 files) | `HDMap` (`MapElement` list + spatial index; also synthesizes `MapElement(RELATION)` lane-topology edges from per-lane `successors` lists — see [Derived lane-topology relations](#derived-lane-topology-relations)) |
| [trajectory.py](trajectory.py) | `Trajectories/<run>/<run>.json` | `list[Pose]` |
| [split_index.py](split_index.py) | `Dataset/{train,val,test}.json` (3DHD) or `samples.json` (production) | `list[SamplePose]` |
| [bev_image.py](bev_image.py) | `HD_BEV/<run>/<ID:06d>.png` (PNG) **or** projects from `PointCloud` | `np.ndarray (1024, 1024, 3) uint8` |
| [coords.py](coords.py) | — | `CRSConverter` (used only by custom adapters; built-ins assume on-disk == working CRS) |
| [taxonomies/](taxonomies/) | — | Per-dataset class-name → canonical `kind` mappings + polygon-to-line conversion rules |

## Coordinate systems

The pipeline operates in a metric, planar CRS — voxelization (40 cm), BEV projection (0.05 m/px), and VRF crops are all in meters. Geographic lat/lon is never accepted internally; the `.bin` format is intrinsically planar (int32-scaled).

Each dataset config declares **one** CRS — the frame the dataset returns and the pipeline operates in. Built-in adapters assume the on-disk `.bin` tiles are in this same CRS:

| Source | CRS | Spec passed to `read_tile` |
|---|---|---|
| 3DHD CityScenes (Hamburg) | `EPSG:32632` (UTM32N) | `BinTileSpec.three_dhd()` (default) |
| Production — Qatar | `EPSG:32639` (UTM39N) | `BinTileSpec.utm_zone(39, "N")` |
| Production — lat/lon at capture | not supported on disk | project to UTM at capture time, then pick the matching `BinTileSpec.utm_zone(...)` |

```yaml
# configs/dataset/3dhd_cityscenes.yaml
crs: "EPSG:32632"

# configs/dataset/production.yaml (Qatar)
crs: "EPSG:32639"
```

If you genuinely need in-pipeline projection (e.g. tiles in one CRS, working frame in another), write a custom dataset adapter that constructs a `CRSConverter` ([coords.py](coords.py)) explicitly in `__getitem__`. The built-in adapters skip this step for simplicity.

## Per-dataset taxonomy

HD-map datasets disagree on class names. 3DHD calls a chevron `shaded_area_marking`; another dataset might call it `chevron` or `hatched_area`. The pipeline operates on a single canonical taxonomy (`solid`, `dashed`, `pedestrian_crossing`, `chevron`, `arrow_*`, …); per-dataset taxonomies translate on ingest.

Each dataset ships its own taxonomy module under [taxonomies/](taxonomies/):

| File | Dataset |
|---|---|
| [taxonomies/three_dhd.py](taxonomies/three_dhd.py) | `THREE_DHD_TAXONOMY` — used by `ThreeDHDDataset` |

A taxonomy carries two pieces:

- **`kind_map`** — `{on_disk_cls: canonical_kind}`. Anything not in the map passes through unchanged. e.g. 3DHD: `solid_line → solid`, `zebra_marking → pedestrian_crossing`, `shaded_area_marking → chevron`.
- **`polygon_to_line_kinds`** — canonical kinds whose entries should be promoted from polygon → centerline polyline at parse time. Used when the source dataset stores a conceptually line-shaped element as a polygon (e.g. 3DHD's `stop_line`). Lets the line detector share features across all line-shaped markings even when the source is polygon-encoded.

To add a new dataset:

1. Create `loaders/taxonomies/<dataset>.py` exporting an `HDMapTaxonomy` instance.
2. Pass it to `HDMap.from_directory(..., taxonomy=...)` from your dataset adapter.
3. Add a row to the table above.

The default (no taxonomy) is identity — `cls` passes through unchanged and no polygon-to-line conversion happens.

## On-disk format spec

### Point-cloud tile (`.bin`)

Structure-of-arrays binary. All little-endian. Scale and offsets are dataset-specific; pass a `BinTileSpec` to `read_tile` to choose them.

| Field | Dtype | Bytes per point | Decoding |
|---|---|---|---|
| `n_points` (header) | `<u4` | 4 (once) | Number of points in this tile |
| `x` | `<i4` | 4 | `x_int / spec.scale + spec.offset_x` |
| `y` | `<i4` | 4 | `y_int / spec.scale + spec.offset_y` |
| `z` | `<i4` | 4 | `z_int / spec.scale + spec.offset_z` |
| `intensity` | `<u2` | 2 | Reflection intensity, `i / 2**16` → [0, 1] |
| `is_ground` | `u1` | 1 | Ground-classification flag (bool) |

Total file size = `4 + n_points * 15` bytes.

`BinTileSpec.three_dhd()` provides the 3DHD defaults (`scale=1000`, `offset_x=500_000`, `offset_y=5_000_000`, CRS UTM32N). For other UTM zones use `BinTileSpec.utm_zone(N, "N"|"S")`.

### `HDPC_TileDefinition.json`

```json
[{"name": "HH_001", "points_utm": [[x1, y1], [x2, y2], ...]}, ...]
```

Each entry's `points_utm` is a closed polygon footprint of one tile in UTM32N.

### Sample / split files

`Dataset/{train,val,test}.json` (3DHD) and `samples.json` (production) share the same per-entry schema:

```json
{"ID": 1, "run_name": "OP_1",
 "loc_data": {"Latitude_deg": 53.549, "Longitude_deg": 9.979, "Altitude_m": 56.5,
              "Yaw_deg": 161.49, "X_m": 564929.23, "Y_m": 5933808.76},
 "bev_path": "HD_BEV/OP_1/000001.png"}
```

`bev_path` is optional. If absent or the PNG is missing, the BEV loader projects from the point cloud at runtime.

### HD_Map JSON files

Each file holds a JSON list. Per-entry keys vary by element type — see [hd_map.py](hd_map.py)'s `_FILE_PARSERS` for the per-file mapping. Common patterns:

- **Point + box** (Signs, Lights): `id, x_utm, y_utm, z_utm, yaw_utm, height, width, …`
- **Polyline** (Curbs, Lanes_Ordinary, Markings_Line): `id, points_utm: [[x, y, z], ...], …`
- **Polygon** (Markings_Polygon_*, Construction_Sites): `id, points_utm: [[x, y, z], ...], …`
- **Point** (Poles, CS_Obstacles_Point): `id, x_utm, y_utm, z_utm, …`

The element type is determined by the file name (not by an inline type field).

### Derived lane-topology relations

3DHD's `Relations.json` only covers sign↔lane and light↔lane edges, not lane→lane connectivity. `HDMap.from_directory(..., derive_lane_relations=True)` (default) compensates by synthesizing extra `MapElement(RELATION)` entries from each `LANE`'s `successors` attribute (`Lanes_Ordinary.json` / `Lanes_Temporary.json`):

- **Geometry**: `Polyline3D` from the predecessor lane's last vertex to the successor's first vertex (gives the spatial index a non-degenerate envelope).
- **`attributes.relation_type`**: `"successor"` / `"merge"` / `"split"` — cardinality-derived (split when the predecessor has ≥2 outgoing edges, merge when the successor has ≥2 incoming, else successor). Matches the `RelationType` enum in [`core.element_types`](../core/element_types.py).
- **`attributes.endpoints_utm`**: `[[x_from, y_from], [x_to, y_to]]` — consumed by `topology_edge_pr_re_f1` in [`training/metrics.py`](../training/metrics.py).

Datasets without the `successors` attribute on lanes contribute no derived relations; pass `derive_lane_relations=False` to skip the synthesis entirely.

### BEV PNG

`HD_BEV/<run_name>/<ID:06d>.png` — 1024×1024 RGB. Per the THMA spec:
- Channel R: reflection intensity, normalized to 0–255
- Channel G: max-z elevation in the pixel's column, normalized to 0–255
- Channel B: min-z elevation, normalized to 0–255
- 0.05 m/pixel, image rotated so vehicle heading is "up"

## Coordinate frames

Everything in `io/` returns coordinates in **UTM32N** (the dataset's native frame). Conversion to:

- **WGS84 lat/lon** — only at export time, via `pyproj` / `utm`.
- **VRF** (vehicle reference frame, x-forward y-left z-up) — done in `data/transforms/crop.py`, not here.

For production data captured in lat/lon/alt, project to UTM (Zone 39N for Qatar) at ingestion in your custom dataset adapter — never store lat/lon in `MapElement.geometry`.

## Adding a new file format

1. Add a new module here that returns a documented native type (numpy array, dataclass, or `MapElement` list).
2. If the format is part of a new dataset variant, the dataset adapter (see [data/datasets/README.md](../data/README.md)) is the only consumer that needs to change. Branches/fusion/export remain untouched.
3. Update the table at the top of this README.
4. Add a smoke test under `tests/io/`.

## Roadmap Tasks

This section tracks task-level work that lands in `loaders/`. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria and ordering.

### Phase 2 — Extended BEV channels (OSM + trajectory)

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

| Task | Status | Acceptance | Cross-folder dependencies |
|---|---|---|---|
| **Add `loaders.osm_channel`** — query OSM road geometry (Overpass API or pre-downloaded `.osm.pbf` for the dataset region) for a given UTM bbox; rasterize to a `(H, W) uint8` road-mask + `(H, W) uint8` heading channel (heading encoded as `(sin(2θ) + 1) * 127.5`). | ⬜ | Returns matching arrays for known fixture bboxes; deterministic for a fixed OSM snapshot | `data.transforms.bev_project` consumes the channels |
| **Add `loaders.trajectory_density_channel`** — aggregate every available trajectory (3DHD `Trajectories/<run>/<run>.json`, future production trajectories) within the sample's UTM bbox; rasterize as `(H, W) uint8` density (capped) + `(H, W) uint8` heading. | ⬜ | Density grows with overlapping trajectories; heading channel encodes flow direction; fixture test with 2 crossing trajectories produces predictable map | `data.transforms.bev_project` consumes the channels |
| **Cache OSM tiles** — fetching from Overpass per sample is slow; download once per dataset region, persist as `<dataset_root>/HD_BEV_OSM/`. Mirror `HD_BEV/` directory structure. | ⬜ | Cold cache builds in N seconds; warm cache loads from disk | None (loaders-only) |
| **Cache trajectory rasterizations** — same idea; pre-render once per sample at dataset-prep time. | ⬜ | Cache hit returns identical arrays to cold render | `scripts/prepare_dataset.py` invokes the precompute path |
| **Document OSM tag set used** — which OSM tags map to "road"? `highway=*` minus `footway`/`pedestrian`/etc. Spell it out in the loaders README so future deployments can configure. | ⬜ | Docstring + README table list the included/excluded tags | None |

**Out of scope for Phase 2**: actually wiring the new channels into the backbone — that's the ground-branch's job (see [src/branches/ground/README.md](../branches/ground/README.md) Phase 2 tasks).

### Phase 6 — Production data ingestion

| Task | Status | Acceptance | Cross-folder dependencies |
|---|---|---|---|
| **Camera-frame loader** — read production-format camera JSON (intrinsics, extrinsics, image path); return as a structured dataclass consumable by `branches.camera`. | ⬜ | Loads a 1-frame production fixture; intrinsics matrix matches expected shape | `data.datasets.production` (calls the loader); `branches.camera` (consumes the output) |
| **Multi-camera support** — production captures may have N cameras (front, side, …). Loader returns `list[CameraFrame]` with per-camera extrinsics. | ⬜ | N-camera fixture loads correctly; missing-camera samples return `[]` (modality dropout handles it) | Phase 5 modality dropout |
