# `branches/aerial/` — 3D aerial branch

Registry name: **`aerial_3d`**.

Operates on the 40 cm cubic voxel grid to detect aerial / vertical elements: traffic signs (incl. vertically stacked stacks), pole-like objects (lampposts, trees, bollards, pillars), and construction obstacles (cones, fences, delineators, site outlines). Inspired by 3DHDNet (Plachetka et al. 2022).

## Heads

| Registry name | File | Element types | Description |
|---|---|---|---|
| `aerial_3d:traffic_sign` | [heads/traffic_sign.py](heads/traffic_sign.py) | `TRAFFIC_SIGN` | Sign detection w/ vertical-stack disambiguation |
| `aerial_3d:pole` | [heads/pole.py](heads/pole.py) | `POLE` | Lampposts, trees, bollards, pillars |
| `aerial_3d:construction` | [heads/construction.py](heads/construction.py) | `CONSTRUCTION_OBSTACLE`, `CONSTRUCTION_SITE` | Cones, fences, delineators, site outlines |

## Configuration — `configs/branches/aerial.yaml`

| Key | Default | Meaning |
|---|---|---|
| `name` | `aerial_3d` | Branch registry name |
| `voxel_size_m` | `0.4` | Cubic voxel edge in meters (3DHDNet §IV-A) |
| `max_points_per_voxel` | `100` | Cap K per voxel; encoder pads up to this |
| `enabled_heads` | `[traffic_sign, pole, construction]` | Which heads to instantiate |
| `heads.<name>.enabled` | `true` | Per-head opt-in (future per-head hyperparams nested here) |

## Implementation plan

### Encoder

[encoder.py](encoder.py) — voxel feature encoder (3DHDNet §IV-A). Two-stage:
1. 1×1 2D conv (`in=10, out=128`) → max along the points-per-voxel axis → repeat → concat → 1×1 conv (`in=256, out=256`) → max → scatter back into a dense `(Nx, Ny, Nz, 256)` voxel grid.
2. Per-point input is augmented with `(intensity, x, y, z, x - mean_x, y - mean_y, z - mean_z, x - voxel_center_x, y - voxel_center_y, z - voxel_center_z)` — 10 features.

`max_points_per_voxel` defaults to 100 (3DHDNet uses K=100). Voxel size 40 cm cubic (configurable).

### Backbone

[backbone.py](backbone.py) — 3D U-Net.
- **Down**: 3 blocks with `(3, 5, 5)` 3D-conv layers and `(64, 128, 256)` channels; strides `(2, 2, 2)` between blocks.
- **Up**: 3 transposed-conv blocks back to original resolution, output 256 channels each.
- All-3D throughout — preserves vertical-stack discrimination (the whole point vs PointPillars / VoxelNet which collapse the z-axis).
- Final concatenation across upsample resolutions yields a feature volume of `(Nx, Ny, Nz, 768)` consumed by heads.

### Detection / regression heads

Per-element 1×1×1 3D conv on the feature volume, producing one anchor per voxel:
- **Existence**: 1 channel sigmoid.
- **Regression**: 7 channels (Δx_pos, Δy_pos, Δz_pos, h, w, sin(2φ), cos(2φ)) per 3DHDNet Eqs. (1)-(3).

For traffic signs, the 2-encoded yaw avoids the front/back ambiguity (LiDAR alone can't tell). For poles, only apex + base are predicted; yaw isn't used. For construction obstacles, mixed geometry — the head emits per-element type accordingly.

### Knowledge distillation (THMA Eqs. 2–4)

A teacher pass produces high-confidence (`S_h`) and low-confidence (`S_l`) outputs. Refined GT is `S_r = (S_g ∩ S_l) ∪ S_h` — drop GT entries the teacher missed AND keep the teacher's own confident detections that GT lacks. Implemented in [training/trainer_3d.py](../../training/trainer_3d.py) as a `DistillTrainer` wrapper around the standard student-only trainer.

### Loss

- **Existence**: focal loss (Lin et al. 2017) — `α=0.25, β=2`. Handles class imbalance.
- **Regression**: smooth L1 (Huber) on the 7 regression channels.
- Combined: `L = w_existence · L_focal + w_reg · L_smooth_l1`. Default `w_existence=2/3, w_reg=1/3` per 3DHDNet §IV-C.

### Confidence

Per-anchor sigmoid existence × NMS-survival flag → ∈ [0, 1]. NMS uses 3DHDNet's "DtL + z-overlap" criterion (line-segment-distance for the planar component, vertical-overlap for stacked signs).

### Inference geometry

Heads emit `MapElement.geometry` in VRF (the voxel grid is VRF-anchored). The branch back-projects to UTM using `Sample.sample_pose` before returning.

## What's wired today

- `AerialBranch` skeleton + 3 head skeletons, all registered. The 3 head skeletons (`heads/traffic_sign.py`, `heads/pole.py`, `heads/construction.py`) still subclass the minimal `branches.base.Head` placeholder — PR-3c retired the legacy `Head` / `DetectorHead` / `ClassifierHead` ABCs from the rest of the codebase but kept this placeholder marker class so the aerial-head skeletons keep importing until Phase 4 migrates them to `QueryHead` equivalents in [src/heads/](../../heads/README.md). Don't add new subclasses of `Head`.
- `AerialBranch.modality = "aerial"` (PR-3b) so once `forward_features` lands in Phase 4 the runner packages the voxel feature volume as `{"aerial": features}` for `QueryHead`s whose `attend_to` includes `"aerial"`. No functional change today — `forward_features` still raises.
- `AerialBranch.__init__` accepts an optional `enabled_heads: list[str] | None`. The runner passes `None` (heads are top-level under `pipeline.yaml > heads:`); the legacy aerial-head registration path runs only when `enabled_heads` is non-empty and is retained until Phase 4.
- `forward_features` / `compute_loss` raise `NotImplementedError` with pointers to this README. The inherited transitional `Branch.forward()` shim would hit the `forward_features` raise via dispatch (used today only by `BranchTrainer.validate`).
- Trainer plumbing in [training/trainer_3d.py](../../training/trainer_3d.py) is wired but stops at the model-forward step.

## Roadmap Tasks

This branch is **deferred to Phase 4** (lands alongside the camera branch, after the query-based fusion + cross-modal head scaffold from Phase 1 is in place). The original plan was to implement anchor-based heads first; we'd then have rewritten them under query fusion. To avoid throwaway code, the aerial branch implementation lands directly under the query-based architecture.

That means:
- `heads/traffic_sign.py`, `heads/pole.py`, `heads/construction.py` (currently `NotImplementedError` skeletons) will be deleted in Phase 1 — heads aren't per-branch under the query-fusion architecture.
- The aerial branch's job becomes "produce voxel features" — no heads, no anchor regression.
- Anchor-based outputs disappear entirely; everything becomes vector outputs (Phase 2 root-README acceptance).

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 4 — Aerial branch as a feature extractor under query-based fusion

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Implement `encoder.py`** — voxel feature encoder (3DHDNet §IV-A two-stage variant: 2D conv → max → repeat → concat → 2D conv → max → scatter). 256/256-channel default. | ⬜ | Forward an `(M, K_max, 4)` voxel-features tensor + `(M, 3)` indices → returns a dense `(B, C, Nx, Ny, Nz)` voxel grid; tests cover the scatter step | None (within branch) |
| **Implement `backbone.py`** — 3D U-Net per 3DHDNet §IV-A: 3 down blocks `(3, 5, 5)` layers @ `(64, 128, 256)` channels; 3 up blocks back to original resolution; final concat across resolutions yields `(B, 768, Nx, Ny, Nz)`. | ⬜ | Backbone forward `(B, 256, 152, 100, 24)` → `(B, 768, 152, 100, 24)`; smoke test with random inputs | None |
| **`AerialBranch.forward_features(sample)`** — encoder → backbone, return the dense voxel feature volume. No heads, no per-sample post-processing. | ⬜ | Production-shaped sample produces matching-shape feature volume; integrates with the query-fusion attention layer | `fusion/README.md` Phase 1 |
| **Delete the anchor-based head skeletons** — `heads/traffic_sign.py`, `heads/pole.py`, `heads/construction.py`. Heads move to the top-level [`src/heads/`](../../heads/README.md) package (cross-modal) under Phase 1. | ⬜ | Files removed; no broken imports anywhere | `branches/README.md` Phase 1 |
| **Knowledge distillation training schedule** — teacher pass on aerial backbone produces `S_h` / `S_l` confidence sets (post-fusion-output, not pre); refined GT `S_r = (S_g ∩ S_l) ∪ S_h` (THMA Eqs. 2-4) supervises a student. Implemented at the trainer level once the per-head queries are stable. | ⬜ | Distillation trainer can produce a student model whose val F1 ≥ teacher's on at least one element type | `training/README.md` Phase 4 |
| **`attend_to` flips on aerial-relevant heads** — `traffic_sign`, `traffic_light`, `pole`, `road_topology` change their `attend_to` from `["ground"]` (Phase 1 placeholder) to include `"aerial"` once features are available. | ⬜ | Per-head config YAMLs updated; smoke test verifies queries cross-attend to aerial features | `branches/README.md` Phase 1, `fusion/README.md` Phase 1 |
| **Document modality-dropout interaction** — when no LiDAR is in a sample (uncommon but possible), the aerial branch is dropped; the fusion layer's traffic_sign / pole / sign queries still get camera features and degrade gracefully. | ⬜ | Sample with `voxel_grid=None` flows through inference without crashing; per-class metrics show expected drop in pole / sign F1 vs all-modalities | `training/README.md` Phase 5 |

### Out of scope for this README

- Per-element-type heads (`traffic_sign`, `pole`, etc.) — those become cross-modal heads under [src/branches/README.md](../README.md) Phase 1.
- Anchor-based regression — deprecated.
- Bbox outputs — deprecated. Signs/lights become point + size/yaw attributes (root README, Phase 2).
