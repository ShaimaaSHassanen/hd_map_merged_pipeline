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

`Sample.has_field(name) -> bool` returns `True` only when the field is populated with real
data (not the empty fallback emitted when an `enable_*` flag is off). It powers the
`Branch.requires` pre-flight check in `BranchTrainer.fit()` — see [training/README.md](../training/README.md).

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

Dataset configs live in [`configs/datasets/`](../../configs/datasets/). Both reference adapters share the params below (defined in [datasets/base.py](datasets/base.py) as `DatasetConfig`); each adds a few of its own. The `split` field is supplied at runtime — train scripts set it directly when building train / val datasets via `training.trainer_base.build_train_val_datasets`.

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

> The `enable_voxelization` / `enable_bev` / `enable_point_cloud` flags are **auto-overridden by the trainer** based on the branch's `Branch.requires` list. Each `scripts/train_*.py` calls `training.trainer_base.dataset_flags_from_requires(branch.requires)` and merges the result into both the `dataset` and `val_dataset` YAML dicts before instantiation. If you set a flag in YAML that the branch needs to be `True`, it'll be flipped to `True` regardless. See [training/README.md](../training/README.md) and [branches/README.md](../branches/README.md#branchrequires--declared-data-dependencies).

### `ThreeDHDConfig` adds:

| Key | Default | Meaning |
|---|---|---|
| `split` | `train` | Which `Dataset/<split>.json` to load (`train` / `val` / `test`) |
| `enable_voxelization` | `true` | If false, `Sample.voxel_grid` is `None` |
| `enable_bev` | `true` | If false, `Sample.bev_image` is a zero-tensor |
| `enable_point_cloud` | `true` | If false, skip reading `.bin` tiles entirely — `Sample.point_cloud` becomes empty. Use when training a branch that only consumes BEV (the ground branch with pre-rendered PNGs) — saves ~100 MB allocator churn per sample, the difference between fitting in 4 GB RAM and a kernel OOM-kill on long runs. Requires `enable_voxelization=false` and pre-rendered BEVs. |
| `tile_cache_size` | `24` | LRU cap on the in-memory tile cache (~100 MB per tile, so default ≈ 2.4 GB). Set to `null` for unbounded (legacy behavior — easy to OOM on a real run; the default reflects the safe choice). |

### `ProductionConfig` adds:

| Key | Default | Meaning |
|---|---|---|
| `enable_voxelization` | `true` | Same as above |
| `enable_bev` | `true` | Same as above |
| `enable_point_cloud` | `true` | Same as above |
| `tile_cache_size` | `24` | Same as above |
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

## Augmentations

[augmentations/](augmentations/) is a separate sub-package — the `Augmenter` ABC + reference transforms applied at *training* time only via [`AugmentedDataset`](augmented_dataset.py). Distinct from `transforms/`, which runs unconditionally inside the dataset adapter. See [augmentations/README.md](augmentations/README.md) for the contract and the GT-aware flip details. The `bev:` block in [configs/training.yaml](../../configs/training.yaml) drives the train-time augmenter chain; aerial / camera blocks are TODO under Phase 1 (Roadmap Tasks below).

## Plugging in your own data

Two paths:

**(a) On-disk format matches 3DHD's binary + JSON layout** — add a one-line config file pointing at your dataset root and specifying the CRS / `BinTileSpec`. No code needed; use the `production` adapter.

**(b) Different on-disk format** — write a custom dataset adapter:

1. Read [datasets/base.py](datasets/base.py) for the `BaseDataset` contract and the `DatasetConfig` defaults.
2. Reuse `loaders/` modules where possible. If your point clouds aren't in the int32-scaled `.bin` format, add a new reader under `loaders/` (then update [loaders/README.md](../loaders/README.md)).
3. Subclass `BaseDataset`, register via `@register_dataset("<name>")`, populate every `Sample` field. Set `gt_elements = None` if you have no GT.
4. Add `configs/datasets/<name>.yaml`.
5. Add `tests/data/test_<name>.py`.
6. Use the `data-source-author` agent to scaffold this — it handles the registry + config + test boilerplate.

## Collation

[collate.py](collate.py) provides `collate_samples` for PyTorch DataLoader. Point clouds and voxel grids stay ragged (per-sample); BEV images are stacked into a `(B, 3, H, W)` tensor.

## Roadmap Tasks

This section tracks task-level work that lands in `data/`. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 3 — `Sample.bev_image` channel growth (backbone-experiments thread)

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`Sample.bev_image` shape: `(H, W, C)`** — currently hard-coded to `(1024, 1024, 3)` in the docstring/contract. Update to "(H, W, C) where C is config-driven (3 by default, 7 with extended channels)." | ⬜ | Field annotation updated; tests assert `bev_image.shape[2]` matches `config.bev_channels` rather than hardcoding 3 | `loaders/README.md` Phase 3 (channel sources), `branches/ground/README.md` Phase 3 (backbone consumes them) |
| **`bev_to_tensor` in `collate.py`** — works for arbitrary channel count today (uses `permute(2, 0, 1)`), but add a test verifying 7-channel collation matches single-sample `bev_to_tensor` exactly. | ⬜ | New test `tests/data/test_collate_multichannel.py` covers 3-channel and 7-channel paths | None |

### Phase 1 — Camera frames on Sample

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`Sample.camera_frames: list[CameraFrame] \| None`** — `None` for 3DHD; populated for production. Each `CameraFrame` carries `image: np.ndarray (H, W, 3)`, `intrinsics: np.ndarray (3, 3)`, `extrinsics: np.ndarray (4, 4)`, `camera_id: str`. | ⬜ | Field added to `Sample`; existing tests pass; new test verifies `camera_frames=None` is the default for 3DHD samples | `branches/camera/README.md` Phase 1, `loaders/README.md` Phase 2 |
| **Production dataset adapter populates `camera_frames`** — `ProductionDataset.__getitem__` reads camera frames via `loaders.camera_frame_loader`. | ⬜ | Production fixture sample has `camera_frames` populated with N entries (one per camera); 3DHD samples still have `camera_frames=None` | `loaders/README.md` Phase 2 |
| **Aerial-modality augmentation** — extend `data/augmentations/` with voxel-space transforms (random rotation about z, voxel dropout, point-feature noise) and add an `aerial:` block under `configs/training.yaml > augmentation`. The factory in `data/augmentations/base.py` already supports per-modality lists; only new `Augmenter` subclasses + a config block are needed. The current augmentation pipeline ships BEV-only; this task fills the aerial gap once `AerialBranch.forward_features` lands. | ⬜ | New `Augmenter` subclasses under `data/augmentations/aerial_*.py`; `tests/data/augmentations/test_aerial_*.py` cover GT-aware behavior; `configs/training.yaml` gains an `aerial:` block alongside `bev:` | `branches/aerial/README.md` Phase 1 |
| **Camera-modality augmentation** — extend `data/augmentations/` with 2D image transforms (color jitter beyond BEV's, blur, photometric distortion, random horizontal flip — but only after the camera intrinsics / extrinsics are mirrored too, otherwise back-projection breaks). Add a `camera:` block under `configs/training.yaml > augmentation`. | ⬜ | New `Augmenter` subclasses under `data/augmentations/camera_*.py`; tests cover the GT-alignment-via-extrinsics-flip invariant; YAML gains a `camera:` block | `branches/camera/README.md` Phase 1 |

### Phase 1 — Modality-presence signaling

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`Sample.modalities_present: set[str]`** — populated by each adapter. 3DHD: `{"ground", "aerial"}`. Production: `{"ground", "aerial", "camera"}` (or a subset if a particular sample is missing a modality). | ⬜ | Field added; both adapters set it correctly; `tests/data/` covers both cases | `training/README.md` Phase 1, `branches/<all>/README.md` Phase 1 |
| **`Sample.has_modality(name) -> bool`** convenience method on `Sample`. | ⬜ | Method exists; used in trainer / fusion to skip absent branches | None |

### Phase 2 — Production-format ingestion

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`ProductionConfig` adds `cameras: list[str]`** — which cameras to load (e.g. `[front, side_left]`). Default: load all available. | ⬜ | Config-driven; defaults preserved; tested with a 2-camera fixture | `loaders/README.md` Phase 2 |
| **Validate camera intrinsics/extrinsics consistency** — at sample-load time, assert that all cameras' extrinsics are in the same vehicle reference frame as the LiDAR pose. | ⬜ | Sanity check raises a clear error on mismatched calibrations | None |
