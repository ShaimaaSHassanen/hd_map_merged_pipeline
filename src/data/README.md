# `data/` — Sample schema, dataset adapters, transforms

Everything that turns raw on-disk data into the unified `Sample` shape that branches consume.

## The `Sample` contract

| Field | Type | Notes |
|---|---|---|
| `sample_pose` | `SamplePose` | ID, run name, lat/lon/alt, yaw, UTM x/y, optional `bev_path` |
| `point_cloud` | `PointCloud` (VRF) | Cropped + z-normalized, x-forward / y-left / z-up |
| `voxel_grid` | `VoxelGrid \| None` | Sparse occupied voxels; `None` if voxelization disabled |
| `bev_image` | `np.ndarray` `(1024, 1024, 3) uint8` | THMA spec (intensity / max-z / min-z) |
| `gt_elements` | `list[MapElement] \| None` | `None` in production / inference mode |
| `meta` | `dict` | Free-form per-sample metadata (CRS, split name, …) |

Both `ThreeDHDDataset` and `ProductionDataset` emit this exact shape. **Branches must never branch on dataset type** — they only check `Sample.has_gt` when GT is required (e.g. loss computation).

## Registered datasets

| Name (registry) | Class | Mode | GT? |
|---|---|---|---|
| `three_dhd` | [datasets/three_dhd.py](datasets/three_dhd.py) | training / eval | ✅ |
| `production` | [datasets/production.py](datasets/production.py) | inference | ❌ |

Used via the registry from `pipeline/runner.py`:

```python
from core.registry import registry
DatasetCls = registry.get_dataset("three_dhd")  # or "production"
```

## Configuration

Dataset configs live in `configs/dataset/`. Both reference adapters share the params below (defined in [datasets/base.py](datasets/base.py) as `DatasetConfig`); each adds a few of its own.

### Shared params (`DatasetConfig`)

| Key | Default | Meaning |
|---|---|---|
| `name` | — | Registry name (`three_dhd` or `production`). Required. |
| `root` | — | Filesystem path to the dataset root. Required. Use `${oc.env:HD_MAP_DATASET_ROOT}` etc. |
| `crs` | `EPSG:32632` | Single CRS — describes both the on-disk `.bin` tiles and the working frame. Built-in adapters assume these are equal. |
| `crop` | extents from 3DHDNet §III-C | VRF crop box: `x_min/x_max/y_min/y_max/z_min/z_max` in meters |
| `voxel_size_m` | `0.4` | Cubic voxel edge for the 3D branch's encoder |
| `max_points_per_voxel` | `100` | Cap per voxel (matches 3DHDNet `K`) |
| `pose_min_spacing_m` | `2.0` | Drop poses closer than this to the previous kept pose (3DHDNet §III-C) |
| `bin_scale` | `1000.0` | `.bin` integer scale: `planar_x = x_int / scale + offset_x` |
| `bin_offset_x` / `bin_offset_y` / `bin_offset_z` | `500_000` / `5_000_000` / `0` | `.bin` integer offsets (3DHD defaults) |

### `ThreeDHDConfig` adds:

| Key | Default | Meaning |
|---|---|---|
| `split` | `train` | Which `Dataset/<split>.json` to load (`train` / `val` / `test`) |
| `enable_voxelization` | `true` | If false, `Sample.voxel_grid` is `None` |
| `enable_bev` | `true` | If false, `Sample.bev_image` is a zero-tensor |

### `ProductionConfig` adds:

| Key | Default | Meaning |
|---|---|---|
| `enable_voxelization` | `true` | Same as above |
| `enable_bev` | `true` | Same as above |
| `crs` | `EPSG:32639` | Override of the base default — Qatar UTM39N |

### Coordinate-system handling

Built-in adapters assume `BinTileSpec.crs == config.crs` — no in-pipeline projection. For lat/lon-native captures, project to UTM at *capture time* (the `.bin` format is planar and won't store geographic lat/lon). If you genuinely need an adapter where on-disk and working CRS differ, write a custom adapter that constructs a `loaders.coords.CRSConverter` explicitly. See [loaders/README.md#coordinate-systems](../loaders/README.md#coordinate-systems).

## Transforms

| File | Purpose |
|---|---|
| [transforms/crop.py](transforms/crop.py) | Translate to pose, rotate by `-yaw`, crop to VRF extent |
| [transforms/normalize.py](transforms/normalize.py) | Subtract mean ground-z; cache the offset for export |
| [transforms/bev_project.py](transforms/bev_project.py) | VRF point cloud → 3-channel BEV (THMA spec) |
| [transforms/voxelize.py](transforms/voxelize.py) | VRF point cloud → sparse occupied-voxel list (3DHDNet-inspired) |
| [transforms/augment.py](transforms/augment.py) | Random translation + yaw — training only |

## Plugging in your own data

Two paths:

**(a) On-disk format matches 3DHD's binary + JSON layout** — add a one-line config file pointing at your dataset root and specifying the CRS / `BinTileSpec`. No code needed; use the `production` adapter.

**(b) Different on-disk format** — write a custom dataset adapter:

1. Read [datasets/base.py](datasets/base.py) for the `BaseDataset` contract and the `DatasetConfig` defaults.
2. Reuse `loaders/` modules where possible. If your point clouds aren't in the int32-scaled `.bin` format, add a new reader under `loaders/` (then update [loaders/README.md](../loaders/README.md)).
3. Subclass `BaseDataset`, register via `@register_dataset("<name>")`, populate every `Sample` field. Set `gt_elements = None` if you have no GT.
4. Add `configs/dataset/<name>.yaml`.
5. Add `tests/data/test_<name>.py`.
6. Use the `data-source-author` agent to scaffold this — it handles the registry + config + test boilerplate.

## Collation

[collate.py](collate.py) provides `collate_samples` for PyTorch DataLoader. Point clouds and voxel grids stay ragged (per-sample); BEV images are stacked into a `(B, 3, H, W)` tensor.
