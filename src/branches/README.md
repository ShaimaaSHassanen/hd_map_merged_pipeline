# `branches/` — detection branches and modular per-element heads

Two reference branches:

| Registry name | Path | Domain | Backbone (planned) | Heads |
|---|---|---|---|---|
| `ground_2_5d` | [ground/](ground/) | Ground elements (2.5D BEV) | SegFormer + MAE pre-train + weakly-supervised fine-tune; **detect-then-classify** with per-class independent weights | `curbs`, `marking_line_detector`, `marking_line_classifier`, `marking_polygon_detector`, `marking_polygon_classifier`, `road_topology` (Phase 0, weak baseline) |
| `aerial_3d` | [aerial/](aerial/) | Aerial / vertical elements (3D PC) | Voxel encoder + 3D U-Net + knowledge distillation | `traffic_sign`, `pole`, `construction` |

> Directory names are `ground/` and `aerial/` (not `2_5d/` and `3d/`) because Python identifiers can't start with a digit. The branch *registry names* (`ground_2_5d`, `aerial_3d`) preserve the dimensionality for clarity in configs and logs.

The ground branch's `forward_features` / `forward` / `compute_loss_batch` are wired end-to-end (SegFormer backbone + 5 heads + target rasterizer + per-head losses). The aerial branch's `forward_features` / `compute_loss` still raise `NotImplementedError` — see each branch's README for status and the implementation plan.

## Branch / Head ABCs

[base.py](base.py) defines the contract:

```python
class Branch(nn.Module):
    name: str
    requires: list[str] = []                                              # Sample fields the branch reads
    enabled_heads: list[str]
    def register_head(self, head: Head) -> None: ...
    def forward_features(self, sample: Sample) -> Tensor: ...             # ABSTRACT — native-space features
    def forward(self, sample: Sample) -> list[MapElement]: ...            # inference (default impl; rarely overridden)
    def compute_loss(self, sample: Sample) -> dict[str, Tensor]: ...      # training
    def load_weights(self, ckpt_dir: Path) -> None: ...
    def fine_tune_head(self, head_name, training_db) -> None: ...         # active-learning hook

class Head(nn.Module):                                                   # legacy — PR-3c deletes
    name: str
    output_element_types: tuple[ElementType, ...]
    def forward_inference(self, features, sample) -> list[MapElement]: ...
    def compute_loss(self, features, sample) -> Tensor: ...

class QueryHead(nn.Module):                                               # Phase 1 multi-modal head ABC
    name: str
    output_element_types: tuple[ElementType, ...]
    attend_to: list[str] = ["ground"]                                     # branches the head's queries cross-attend to
    def forward_inference(self, features_per_branch: dict[str, Tensor], sample) -> list[MapElement]: ...
    def compute_loss(self, features_per_branch: dict[str, Tensor], sample) -> Tensor: ...
    def freeze_all_except_class(self, class_name: str) -> None: ...        # active-learning hook
```

The legacy `Head` / `DetectorHead` / `ClassifierHead` ABCs are still in use by the existing concrete heads under [branches/ground/heads/](ground/heads/). PR-3a (landed) introduced `QueryHead` alongside them — multi-modal-shaped from day one (`features_per_branch: dict[str, Tensor]`, not a single `Tensor`) so the cross-modal contract is locked in before Phase 4 wires up aerial / camera. PR-3b migrates the existing heads to `QueryHead`; PR-3c deletes the legacy ABCs. New heads land in the [top-level `heads/` package](../heads/README.md) (sibling to `branches/`), not under any specific branch.

`forward_features` is the abstract method concrete branches implement; it returns the
branch's native-space feature tensor. The default `Branch.forward()` calls
`forward_features(sample)` once and dispatches the resulting features to each registered
head's `forward_inference(features, sample)`, concatenating the emitted `MapElement`s.
Concrete branches normally only need to implement `forward_features` + `compute_loss` —
overriding `forward()` is reserved for branches that need non-standard head dispatch.

### `Branch.requires` — declared data dependencies

Each concrete branch sets `requires: list[str]` to the `Sample` fields its forward / loss path
reads. `GroundBranch.requires = ["bev_image"]`; `AerialBranch.requires = ["voxel_grid"]`. The
training scripts (`scripts/train_ground.py`, `scripts/train_aerial.py`) pass this list through
`training.trainer_base.dataset_flags_from_requires` to auto-set the matching `DatasetConfig.enable_*`
flags before the dataset is instantiated — a YAML that left `enable_bev` unset still works for
a ground branch that requires `bev_image`. `BranchTrainer.fit()` then pulls one sample and
hard-fails with `ValueError` if any required field arrived empty (via `Sample.has_field(name)`),
so a misconfigured run aborts before the first batch instead of silently feeding zero-tensors
into autograd.

## Conventions

1. **Heads are one-per-file.** Each head lives at `branches/<branch>/heads/<head_name>.py` and registers itself with `@register_head("<branch>:<head_name>")`.
2. **Heads never import across branches.** A 2.5D head must not touch `branches/3d/` — cross-branch coordination happens in `fusion/`.
3. **Heads emit `MapElement`s only.** No tensors leaking into the runner.
4. **Confidence** is in `[0, 1]`. The router uses it to split into export vs review.
5. **Descriptors** (the `V_i` vector from THMA Eq. 1) are optional but encouraged — fusion uses them for cross-branch dedup.

## Adding a new head

Use the `head-author` agent — it scaffolds the file, registers it, adds the config entry + threshold, writes a test stub, and updates this README's branch table.

Manually, the steps are:

1. Confirm the target `ElementType` exists in [core/element_types.py](../core/element_types.py); add it if not.
2. Pick the branch and create `branches/<branch>/heads/<head>.py`. Subclass the branch's `Head*` ABC. Implement `forward_inference` and `compute_loss`.
3. Decorate the class with `@register_head("<branch>:<head>")`.
4. Import the new module from `branches/<branch>/heads/__init__.py` so the registry sees it on package import.
5. Add a config entry under `configs/branches/<branch>.yaml > heads: <head_name>`.
6. Add a confidence threshold under `configs/pipeline.yaml > confidence.thresholds.<element_type>`.
7. Update the head list in this README's branch table and in the branch's own README.

## Roadmap Tasks

This section tracks work that lives in `branches/` but is cross-branch — primarily the Phase 1 refactor that moves heads out of per-branch packages into a top-level cross-modal [`src/heads/`](../heads/README.md) package (sibling to `src/branches/`), and the Phase 4 wiring of aerial + camera as feature extractors. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 1 — Cross-modal heads scaffold (per-branch heads → per-element-type heads)

The "heads belong to a branch" model is wrong for multi-modal detection. A lane-marking head needs ground BEV (where markings are visible top-down) AND camera RGB (where color is recoverable). A traffic-sign head needs aerial 3D (3D position) AND camera RGB (face content). Bolting cross-branch coordination onto the current per-branch hierarchy means every head reaches into other branches' internals — that's worse than the current state.

**The refactor**: heads move from `branches/<branch>/heads/` to a top-level [`src/heads/`](../heads/README.md) package (sibling to `src/branches/`, not nested under it — heads can't import from `branches/` per CLAUDE.md rule 5). Each head declares which branch features its queries cross-attend to (`attend_to: list[str]`). Branches become pure feature extractors.

**Single-modality at this point.** Phase 1 lays the infrastructure — only ground exists, so every head's `attend_to` is `["ground"]` until Phase 4 lands aerial + camera and flips the lists.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **New `QueryHead` base class** in `branches/base.py` — replaces `DetectorHead` and `ClassifierHead`. Fields: `name`, `output_element_types`, `attend_to`, `decoder_kind` (`polyline` / `polygon` / `point_attrs` / `lane_graph`), `classes` (per-class binary classifiers retained for fine-tune compatibility). | 🟡 | ABC defined (PR-3a, landed) and lives alongside the legacy `Head` / `DetectorHead` / `ClassifierHead` until PR-3c deletes them. `forward_inference` / `compute_loss` take `features_per_branch: dict[str, Tensor]` (multi-modal-shaped from day one). `freeze_all_except_class` migrated onto `QueryHead`. Acceptance ✅ requires PR-3b (heads migrated) + PR-3c (legacy ABCs deleted). | `core` (no schema change), `fusion/README.md` Phase 1 |
| **New top-level `src/heads/` package** — file per head, organized by **element type / decoder shape** rather than by branch (sibling to `src/branches/` because heads can't import from `branches/`; see [src/heads/README.md](../heads/README.md)). Initial heads: `lane_marking.py`, `curbs.py`, `marking_polygon.py` (covers chevron + arrows + zebra), `traffic_sign.py`, `traffic_light.py`, `pole.py`, `construction.py`, `road_topology.py` (migrated from the Phase 0 ground-branch head; gains learnable cross-attention here). Aerial-/camera-only heads ship as scaffolds with `attend_to=["ground"]` until Phase 4. | 🟡 | PR-3a (landed) created the package skeleton + moved shared helpers (`_classifier.py` `PerClassClassifier`, `_bev_utils.py` `bev_pixel_to_utm` + `elements_from_mask`); legacy paths under `branches/ground/heads/` became thin re-export shims. PR-3b lands the 8 concrete heads with config-driven `attend_to`. | `fusion/README.md` Phase 1, `branches/ground/README.md` Phase 0 (the head's first incarnation) |
| **Move per-class classifier weights** — the active-learning `freeze_all_except_class` API stays. Now lives on `QueryHead` and operates on per-class query-decoder weights. | 🟡 | PR-3a (landed) added the method on `QueryHead` (default impl mirrors `ClassifierHead.freeze_all_except_class` — looks for `self.classifier`). Acceptance ✅ requires PR-3b's per-class query weights. | `training.head_finetuner` |
| **Delete `BinaryDetectorHead` / `PerClassClassifierHead` BEV concretes** — replaced by `QueryHead`. | ⬜ | `PerClassClassifier` helper survives at its new canonical home [src/heads/_classifier.py](../heads/_classifier.py) (with a back-compat re-export shim at `branches/ground/heads/_classifier.py` until PR-3c). | `branches/ground/README.md` Phase 1 |
| **Branch ABC: `forward_features(sample) -> Tensor`** — replaces per-branch `forward(sample)` as the abstract method. Each branch returns its native-space features; the inherited default `Branch.forward()` dispatches those features to every registered head's `forward_inference`. Ground branch implements first; aerial / camera follow in Phase 4. | ✅ | `Branch.forward_features` is the new abstract method; default `Branch.forward()` calls it once + iterates `self.heads`. `GroundBranch.forward_features(sample)` (single) + `forward_features_batch(samples)` (batched) return `(B, C, S, S)` post-decoder; aerial branch raises `NotImplementedError` in `forward_features` (Phase 4). Covered by `tests/branches/test_ground_forward_features.py` (4 tests: single shape, batched shape, golden parity vs manual feature + per-head dispatch, single-vs-batched feature parity). | `branches/ground/README.md` Phase 1 |
| **`Branch.requires: list[str]`** — each branch class declares which `Sample` fields it needs (`"bev_image"`, `"voxel_grid"`, `"camera_frames"`). `scripts/train_*.py` translate this list via `training.trainer_base.dataset_flags_from_requires` and overwrite the dataset YAML's `enable_*` flags before instantiation. `BranchTrainer.fit()` validates the first training sample against `branch.requires` (using `Sample.has_field`) — a missing field raises a clear `ValueError` instead of silently emitting empty data and failing later in autograd. Ground branch declares `["bev_image"]`; aerial declares `["voxel_grid"]` (full forward lit up in Phase 4); camera will declare `["camera_frames"]` in Phase 4. | ✅ | Trainer with `branch=ground_2_5d` against `enable_point_cloud: false` succeeds; trainer instantiated with a deliberately-disabled BEV / voxel grid raises `ValueError: branch '<name>' requires [...] but DatasetConfig has the matching enable_* flag disabled`. Covered by `tests/branches/test_branch_requires.py` (13 tests: happy path, error path, `Sample.has_field` semantics). | `data/README.md`, `training/README.md` |
| **Update head registry naming** — keys become `head:<element_type>:<class>` rather than `<branch>:<head>`. E.g. `head:lane_marking:solid` instead of `ground_2_5d:marking_line_classifier:solid`. | ⬜ | Registry lookup works; existing config YAML keys updated; `tests/branches/test_registry_population.py` covers the new keys | `core/registry.py` (no API change, just key conventions) |

### Phase 4 — Aerial + Camera branches plug into the scaffold

Both branches conform to the `Branch.forward_features(sample) -> Tensor` contract established in Phase 1, and declare their `requires` (also from Phase 1 — e.g. aerial sets `requires=["voxel_grid"]`, camera sets `requires=["camera_frames"]`). The heads from Phase 1 already exist and gain access to richer features when these land.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Aerial branch implements `forward_features`** — voxel encoder + 3D U-Net land here. | ⬜ | `AerialBranch.forward_features(sample)` returns the documented voxel feature volume | `branches/aerial/README.md` Phase 4 |
| **Camera branch implements `forward_features`** — 2D image backbone (ResNet50 / ViT-B), camera-frame loader, intrinsics/extrinsics handling. | ⬜ | `CameraBranch.forward_features(sample)` returns the documented per-camera feature tensor | `branches/camera/README.md` Phase 4 |
| **`attend_to` flips on multi-modal heads** — `traffic_sign`, `traffic_light`, `pole` → `[aerial, camera]`; `lane_marking`, `curbs`, `marking_polygon` → `[ground, camera]`; `road_topology` → `[ground, aerial]`. Per-head config YAMLs updated. | ⬜ | Smoke test verifies queries cross-attend to the expected modalities; per-class F1 on ground-only baseline retained as a regression check | `branches/aerial/README.md` Phase 4, `branches/camera/README.md` Phase 4 |
| **Aerial / camera branches set `requires`** — `AerialBranch.requires = ["voxel_grid"]`, `CameraBranch.requires = ["camera_frames"]`. The Phase 1 trainer auto-config picks these up automatically; aerial training against `enable_point_cloud: false` now raises a clear `ValueError`. | ⬜ | Aerial / camera classes have the attribute; the Phase 1 happy-path / error tests extend to cover them. | `data/README.md`, `training/README.md` |
