# `branches/camera/` — 2D camera branch

Registry name: **`camera_2d`** (planned).

Perspective-RGB modality. Helps disambiguate:
- White vs yellow lane markings (color hard to recover from BEV intensity alone)
- Tree trunks vs metal poles (very different RGB texture; identical from above)
- Pavement vs road surface (subtle BEV intensity difference; obvious in RGB)
- Sign / light face content (semantic recognition; not in PC)

3DHD has **no camera data**, so this branch validates only on production data — Phase 4 is the first end-to-end test on real inputs. Until then it's wired-but-unvalidated (synthetic-tensor smoke tests only).

## Architecture (planned for Phase 3)

```
camera frames (per-camera) → camera-frame loader → 2D image backbone → feature pyramid
   (RGB + intrinsics + extrinsics)        (resnet50 / vit-b)        (consumed by query fusion from Phase 1)
```

A typical sample has multiple cameras (front / side-left / side-right / back). Each camera frame is encoded independently; per-camera features are stacked and tagged with camera identity for the fusion layer to disambiguate.

The camera branch lands directly under the query-based-fusion architecture established in Phase 1 — it exposes `forward_features(sample) -> Tensor` only (no per-branch heads), and per-head cross-modal queries from the top-level [`src/heads/`](../../heads/README.md) package cross-attend.

## Configuration (planned)

`configs/branches/camera.yaml`:

| Key | Default | Meaning |
|---|---|---|
| `name` | `camera_2d` | Registry name |
| `backbone_variant` | `resnet50` | `resnet50` / `resnet101` / `vit_b_16` |
| `backbone_pretrained` | `true` | ImageNet-pretrained init |
| `image_size` | `[896, 1600]` | Input resolution per camera frame |

Per-camera intrinsics + extrinsics are loaded from the production dataset's camera JSON (one file per run). Frame-to-vehicle transforms cached at sample-load time.

## Roadmap Tasks

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 3 — Camera branch wired

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Create `branches.camera` package** — directory, `__init__.py`, registration plumbing matching ground / aerial. | ⬜ | `from branches.camera import CameraBranch` resolves; `registry.get_branch("camera_2d")` returns the class | `branches/__init__.py` (import the package for registry side-effects) |
| **`backbone.py`** — wrap `torchvision.models.resnet50` (or HF `ViTModel` for ViT-B option); return per-camera feature pyramid. | ⬜ | Forward `(B, 3, 896, 1600)` → matching feature shapes; pretrained weights load successfully | `environment.yml` (add `torchvision` if not already there — it's a pytorch dep so already present) |
| **Camera-frame loader** — read production-format camera JSON (intrinsics, extrinsics, image path); yield a `CameraFrame` dataclass. | ⬜ | Test fixture: 1 sample × 4 cameras → 4 `CameraFrame`s with intrinsics+extrinsics+image | `loaders/` (Phase 4 task; this branch consumes the loader's output) |
| **Sample schema extension** — `Sample.camera_frames: list[CameraFrame] \| None`. `None` for 3DHD; populated for production. | ⬜ | `data.sample` updated; `tests/data/test_*` pass; legacy code unaffected | `data/README.md` Phase 3 |
| **`CameraBranch.forward_features(sample) -> Tensor`** — runs each camera frame through the backbone, returns a feature tensor consumed by the cross-modal queries from Phase 1. | ⬜ | Synthetic-input test: 4 random `(3, 896, 1600)` tensors → `forward_features` returns the documented shape | `fusion/README.md` Phase 1 |
| **Synthetic-input smoke test** — random `(B, 3, H, W)` input verifies forward + gradients flow. Cannot test against real GT until Phase 4. | ⬜ | `tests/branches/test_camera_branch_smoke.py` passes | `transformers` / `torchvision` |
| **Branch ABC compliance** — `forward_features(sample) -> Tensor`; no per-branch heads (the camera branch is a pure feature extractor under the Phase 1 architecture). | ⬜ | Inherits cleanly from `Branch`; no `register_head("camera_2d:*")` calls anywhere | `branches/base.py`, `branches/README.md` Phase 1 |
| **`attend_to` flips on camera-relevant heads** — `lane_marking`, `curbs`, `marking_polygon`, `traffic_sign`, `traffic_light`, `pole` change `attend_to` from `["ground"]` (or `[ground, aerial]`) to include `"camera"`. | ⬜ | Per-head config YAMLs updated; smoke test verifies queries cross-attend to camera features | `branches/README.md` Phase 1, `fusion/README.md` Phase 1 |

### Phase 3 — Modality dropout (folded into the camera-branch landing)

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Skip the branch when `sample.camera_frames is None`** — implemented at the runner / trainer level (modality dropout is cross-cutting), but the branch itself must tolerate being asked to forward an empty frame list (returns an empty / sentinel feature tensor the fusion layer expects). | ⬜ | Calling `forward_features(sample_with_no_camera)` doesn't crash; returns the empty / sentinel features the fusion layer expects | `training/README.md` Phase 3, `data/README.md` Phase 3 |

### Phase 4 — End-to-end exercise on production data

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **First real-data forward pass** — production sample with 4 camera frames; run the camera branch end-to-end; verify feature shapes, no shape mismatches with the loader's output. | ⬜ | Production fixture ingested; backbone produces features without crashes | `pipeline/README.md` Phase 4 |
| **Visual sanity check** — pick 5 production samples; visualize per-camera feature-map activations on the input image. | ⬜ | Activation maps look sensible (high on edges, lane markings, signs); written up in `docs/baselines/phase_4.md` | None |

## Implementation status

⬜ Not started. Lands in **Phase 3** of the [root roadmap](../../../README.md#phase-3--aerial--camera-branches), after the cross-modal head scaffold from Phase 1 is in place.
