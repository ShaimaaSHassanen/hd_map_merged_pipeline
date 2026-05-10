# `data/augmentations/` — train-time, GT-aware sample transforms

`Sample` → `Sample` transforms applied at *training* time only via [`AugmentedDataset`](../augmented_dataset.py). Val / test datasets stay raw. Distinct from [`data/transforms/`](../transforms/), which runs unconditionally inside the dataset adapter.

## `Augmenter` ABC

```python
class Augmenter(ABC):
    name: str = ""

    @abstractmethod
    def __call__(self, sample: Sample, rng: np.random.Generator) -> Sample:
        ...
```

Contract:

- Mutating the returned sample is allowed (callers expect it).
- **GT alignment must be preserved** — if you flip the BEV pixels, flip `gt_elements` too. Loss is computed against the GT geometries; misalignment silently corrupts training.
- Each augmenter samples its own probability `p` per call (the augmenter decides whether to fire on this sample). `p=1.0` always fires.
- `rng` is supplied by the caller (`AugmentedDataset` seeds it from `(seed, epoch_seed, index)`). Augmenters never instantiate their own RNG — that breaks determinism in tests.

## Reference transforms

| Class | Modality | GT-aware | Notes |
|---|---|---|---|
| [`BEVRandomFlip`](random_flip.py) | BEV image | ✅ | Mirrors the BEV pixels and flips `gt_elements` polylines/polygons through the corresponding VRF axis (UTM → VRF rotation, flip, rotate back). `axis="horizontal"` (left/right relative to vehicle heading) is the typical training augmenter. **Note**: stop lines / chevrons / arrows have explicit orientation — flipping turns a left-turn arrow into a right-turn arrow. Disable for arrow-classifier training or keep `p` low until per-class swap rules land |
| [`BEVColorJitter`](color_jitter.py) | BEV image | n/a | Per-channel brightness + contrast on the BEV `uint8` array. The 3DHD BEV is `(intensity, max_z, min_z)` — LiDAR-derived, not RGB — so saturation / hue jitter doesn't apply (left to the camera-modality augmenter when Phase 1 lands) |

## Config-driven factory

`build_augmenters_from_config(spec)` converts a YAML augmenter list into an ordered chain of `Augmenter` instances. The lazy registry in [base.py](base.py) maps `type:` strings to fully-qualified class paths; unknown types raise `ValueError` with the valid options listed.

YAML shape (lives under `configs/training.yaml > augmentation`):

```yaml
augmentation:
  bev:
    - { type: random_flip, axis: horizontal, p: 0.5 }
    - { type: color_jitter, brightness: 0.1, contrast: 0.1, p: 0.5 }
  # TODO(Phase 1): aerial: [...] and camera: [...] blocks land with those branches.
```

`scripts/train_ground.py` calls `build_augmenters_from_config(cfg["augmentation"]["bev"])`, wraps the train dataset in `AugmentedDataset(base, augmenters)`, and passes that to the trainer. Val datasets are never wrapped.

## Adding a new augmenter

1. Subclass `Augmenter`. Implement `__call__(sample, rng) -> Sample`. Validate constructor args; sample `p` once at the top.
2. Register the type string in [base.py](base.py)'s `_TYPE_TO_CLASS_LAZY` map.
3. Re-export from [`__init__.py`](__init__.py).
4. Add a unit test under `tests/data/augmentations/test_<name>.py` covering both the no-fire path (`p=0.0`) and the GT-alignment invariant when applicable (a deliberately-asymmetric GT that should round-trip through flip-and-flip-back).

## Phase 1 TODO

Aerial-modality augmentations (random rotation about z, voxel dropout, point-feature noise) and camera-modality augmentations (image color jitter, photometric distortion, GT-aware horizontal flip with extrinsics mirroring) land in Phase 1. The factory already supports per-modality lists; only new `Augmenter` subclasses + new YAML blocks under `configs/training.yaml > augmentation` are needed. See [data/README.md](../README.md)'s Roadmap Tasks Phase 1.
