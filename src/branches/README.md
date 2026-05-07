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
    modality: str = ""                                                    # short alias used as features_per_branch key
    requires: list[str] = []                                              # Sample fields the branch reads
    heads: nn.ModuleDict                                                   # transitional — trainer's compute_loss_batch / _save_all_heads still use it; PR-5 retires
    def forward_features(self, sample: Sample) -> Tensor: ...             # ABSTRACT — native-space features
    def forward(self, sample: Sample) -> list[MapElement]: ...            # transitional shim — used by trainer.validate; PR-5 retires
    def compute_loss(self, sample: Sample) -> dict[str, Tensor]: ...      # training
    def named_components(self) -> Iterator[tuple[str, str, nn.Module]]: ...  # PR-4 trainable-component contract

class QueryHead(nn.Module):                                               # only head ABC after PR-3c
    name: str
    output_element_types: tuple[ElementType, ...]
    attend_to: list[str] = ["ground"]                                     # branches the head's queries cross-attend to
    def forward_inference(self, features_per_branch: dict[str, Tensor], sample) -> list[MapElement]: ...
    def compute_loss(self, features_per_branch: dict[str, Tensor], sample) -> Tensor: ...
    def freeze_all_except_class(self, class_name: str) -> None: ...        # active-learning hook

class Head(nn.Module): pass                                               # placeholder — only retained so aerial heads under branches/aerial/heads/ keep working until Phase 4
```

PR-3c (landed) retired the legacy `Head` / `DetectorHead` / `ClassifierHead` ABCs along with `Branch.register_head`, `Branch.enabled_heads`, `Branch.load_weights`, and `Branch.fine_tune_head`. `QueryHead` is the only head ABC. The minimal `Head` placeholder marker stays only so the aerial heads under [`branches/aerial/heads/`](aerial/heads/) keep importing until Phase 4 migrates them to `QueryHead`-based equivalents in [src/heads/](../heads/README.md) — don't add new subclasses.

`forward_features` is the abstract method concrete branches implement; it returns the
branch's native-space feature tensor. The pipeline runner ([pipeline/runner.py](../pipeline/runner.py))
calls `forward_features` once per branch, packages the results as a
`features_per_branch: dict[str, Tensor]` keyed by each branch's `modality`, and dispatches
that dict to the top-level heads listed in `pipeline.yaml > heads:`. Each head's
`SourceInfo.branch` is post-stamped to the branch whose modality first appears in the head's
`attend_to`. The default `Branch.forward()` is a transitional shim retained only for
`training.trainer_base.BranchTrainer.validate` (which still calls `branch.forward(sample)`
per-branch); PR-5 retires it.

### `Branch.modality` — modality alias decoupled from registry name

Each concrete branch sets `modality: str` to the short alias used as a key in
`features_per_branch` and matched against `QueryHead.attend_to` lists.
`GroundBranch.modality = "ground"`, `AerialBranch.modality = "aerial"`. This keeps modality
identity decoupled from the registry name (e.g. `GroundBranch.name = "ground_2_5d"` but
`modality = "ground"`) so head `attend_to` lists stay readable. Both the runner and the
transitional `Branch.forward()` fall back to `self.name` when `modality` is empty, but
concrete branches should set it explicitly. PR-3b (landed) introduced this — heads now see a
`dict[str, Tensor]` instead of a single `Tensor`, locking in the multi-modal dispatch shape
before Phase 4 plugs in additional branches.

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

### `Branch.named_components` — trainable-component contract

PR-4 (landed) added `named_components()` on the ABC. Yields `(category, name, module)` triples for every trainable component a branch *owns* — today just the backbone. The default impl yields `("backbones", self.name, self.backbone)` when `self.backbone` exists; concrete branches with multiple parameter-bearing modules override.

Heads, fusion, and decoders are **not** owned by branches — they're top-level and live in the trainer's `top_level_components: dict[str, dict[str, nn.Module]]`. `training.trainer_base.iter_trainable_components(branch, top_level_components)` is the shared walk both the trainer and non-trainer callers (eval, export, future per-component freeze) use. Saved checkpoints land at `<ckpt_dir>/<category>/<name>.{pt,best.pt,json}`. See [training/README.md#checkpoint-conventions](../training/README.md#checkpoint-conventions).

The pre-PR-4 `<ckpt_dir>/<branch>/<head>.pt` layout silently dropped the SegFormer backbone fine-tune (the backbone wasn't in the saved set); PR-4 fixed that and the regression test pins it.

## Conventions

1. **Heads are one-per-file.** Each new head lives at [`src/heads/<head_name>.py`](../heads/README.md) and registers itself with `@register_head("head:<element_type>:<class>")`. (PR-3c retired the legacy `<branch>:<head_name>` keys + the back-compat shims under `branches/ground/heads/`.)
2. **Heads never import across branches.** Heads live in the top-level `src/heads/` package and consume features through the `features_per_branch: dict[str, Tensor]` dict — no direct `branches.*` imports — so the rule is enforced by location, not convention.
3. **Heads emit `MapElement`s only.** No tensors leaking into the runner.
4. **Confidence** is in `[0, 1]`. The router uses it to split into export vs review.
5. **Descriptors** (the `V_i` vector from THMA Eq. 1) are optional but encouraged — fusion uses them for cross-branch dedup.

## Adding a new head

Use the `head-author` agent — it scaffolds the file, registers it, adds the config entry + threshold, writes a test stub, and updates this README's branch table.

Manually, the steps are:

1. Confirm the target `ElementType` exists in [core/element_types.py](../core/element_types.py); add it if not.
2. Create `src/heads/<head>.py`. Subclass `QueryHead` (or one of the BEV bases in [src/heads/_bev_bases.py](../heads/_bev_bases.py)). Implement `forward_inference(features_per_branch, sample)` and `compute_loss(features_per_branch, sample)`. Set `attend_to` to the modality aliases the head's queries should cross-attend to.
3. Decorate the class with `@register_head("head:<element_type>:<class>")`.
4. Import the new module from `src/heads/__init__.py` so the registry sees it on package import.
5. Add the head's registry key (`head:<element_type>:<class>`) to the top-level `heads:` list in `configs/pipeline.yaml` (runner) and to `enabled_heads:` in `configs/branches/<branch>.yaml` (trainer).
6. Create `configs/heads/<key_with_colons_as_underscores>.yaml` with the head's `loss_weight` and constructor `kwargs`.
7. Add a confidence threshold under `configs/pipeline.yaml > confidence.thresholds.<element_type>`.
8. Update the head list in this README's branch table and in [src/heads/README.md](../heads/README.md).

## Roadmap Tasks

This section tracks work that lives in `branches/` but is cross-branch — primarily the Phase 1 refactor that moves heads out of per-branch packages into a top-level cross-modal [`src/heads/`](../heads/README.md) package (sibling to `src/branches/`), and the Phase 4 wiring of aerial + camera as feature extractors. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 1 — Cross-modal heads scaffold (per-branch heads → per-element-type heads)

The "heads belong to a branch" model is wrong for multi-modal detection. A lane-marking head needs ground BEV (where markings are visible top-down) AND camera RGB (where color is recoverable). A traffic-sign head needs aerial 3D (3D position) AND camera RGB (face content). Bolting cross-branch coordination onto the current per-branch hierarchy means every head reaches into other branches' internals — that's worse than the current state.

**The refactor**: heads move from `branches/<branch>/heads/` to a top-level [`src/heads/`](../heads/README.md) package (sibling to `src/branches/`, not nested under it — heads can't import from `branches/` per CLAUDE.md rule 5). Each head declares which branch features its queries cross-attend to (`attend_to: list[str]`). Branches become pure feature extractors.

**Single-modality at this point.** Phase 1 lays the infrastructure — only ground exists, so every head's `attend_to` is `["ground"]` until Phase 4 lands aerial + camera and flips the lists.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **New `QueryHead` base class** in `branches/base.py` — replaces `DetectorHead` and `ClassifierHead`. Fields: `name`, `output_element_types`, `attend_to`, `decoder_kind` (`polyline` / `polygon` / `point_attrs` / `lane_graph`), `classes` (per-class binary classifiers retained for fine-tune compatibility). | ✅ | ABC defined (PR-3a, landed); the five ground-attending heads migrated to `QueryHead` subclasses (PR-3b, landed) and live in [src/heads/](../heads/README.md) registered under `head:<element_type>:<class>`. `forward_inference` / `compute_loss` take `features_per_branch: dict[str, Tensor]` (multi-modal-shaped from day one). `freeze_all_except_class` migrated onto `QueryHead`. PR-3c (landed) deleted the legacy `Head` / `DetectorHead` / `ClassifierHead` ABCs along with `branches/ground/heads/`. | `core` (no schema change), `fusion/README.md` Phase 1 |
| **New top-level `src/heads/` package** — file per head, organized by **element type / decoder shape** rather than by branch (sibling to `src/branches/` because heads can't import from `branches/`; see [src/heads/README.md](../heads/README.md)). Initial heads: `curbs.py`, `marking_line.py`, `marking_polygon.py`, `road_topology.py` (migrated from the Phase 0 ground-branch head; gains learnable cross-attention here). Phase 4 will add the aerial-/camera-only heads (`traffic_sign.py`, `traffic_light.py`, `pole.py`) once the corresponding branches land. | ✅ | PR-3a (landed) created the package skeleton + moved shared helpers (`_classifier.py` `PerClassClassifier`, `_bev_utils.py` `bev_pixel_to_utm` + `elements_from_mask`); legacy paths under `branches/ground/heads/` became thin re-export shims. PR-3b (landed) added `_bev_bases.py` (`BEVBinaryDetectorQueryHead` + `BEVPerClassClassifierQueryHead`) and the 5 concrete ground-attending heads, all `attend_to=["ground"]`. PR-3c (landed) deleted the back-compat shims — `src/heads/` is now the only home. | `fusion/README.md` Phase 1, `branches/ground/README.md` Phase 0 (the head's first incarnation) |
| **Move per-class classifier weights** — the active-learning `freeze_all_except_class` API stays. Now lives on `QueryHead` and operates on per-class query-decoder weights. | 🟡 | PR-3a (landed) added the method on `QueryHead` (default impl looks for `self.classifier` exposing `freeze_all_except`). PR-3b's `BEVPerClassClassifierQueryHead` exposes a `self.classifier: PerClassClassifier` so the default impl works out-of-the-box. Acceptance ✅ requires the eventual per-class query weights once the learnable decoders land. | `training.head_finetuner` |
| **Delete `BinaryDetectorHead` / `PerClassClassifierHead` BEV concretes** — replaced by `QueryHead`. | ✅ | PR-3c (landed) deleted `branches/ground/heads/` outright; `PerClassClassifier` lives canonically at [src/heads/_classifier.py](../heads/_classifier.py). | `branches/ground/README.md` Phase 1 |
| **Drop `Branch.heads` / `register_head` / `enabled_heads`** — heads live at top level under `src/heads/`; the runner dispatches features to them by `attend_to`. | 🟡 | PR-3c (landed) removed `register_head`, the `enabled_heads` constructor parameter, `load_weights`, and `fine_tune_head` from `Branch`. `self.heads: nn.ModuleDict` is retained as a transitional container that the trainer's `compute_loss_batch` / `_save_all_heads` still populate; PR-5 retires it once the trainer dispatch lifts to top-level heads. | `pipeline/README.md` Phase 1, `training/README.md` Phase 1 |
| **Drop default `Branch.forward` shim** — runner no longer calls it; trainer.validate is the only remaining caller. | 🟡 | PR-3c (landed) rewrote the runner to feature-centric dispatch. `Branch.forward` survives as a transitional shim used only by `BranchTrainer.validate`; PR-5 retires it. | `pipeline/README.md` Phase 1, `training/README.md` Phase 1 |
| **Delete `branches/ground/heads/`** — directory + all contents (`base.py`, `_classifier.py`, `curbs.py`, `marking_line.py`, `marking_polygon.py`, `road_topology.py`). | ✅ | PR-3c (landed) deleted the directory; `src/heads/` is the only home. | `branches/ground/README.md` Phase 1 |
| **Branch ABC: `forward_features(sample) -> Tensor`** — replaces per-branch `forward(sample)` as the abstract method. Each branch returns its native-space features; the inherited default `Branch.forward()` dispatches those features to every registered head's `forward_inference`. Ground branch implements first; aerial / camera follow in Phase 4. | ✅ | `Branch.forward_features` is the new abstract method; default `Branch.forward()` calls it once + iterates `self.heads`. `GroundBranch.forward_features(sample)` (single) + `forward_features_batch(samples)` (batched) return `(B, C, S, S)` post-decoder; aerial branch raises `NotImplementedError` in `forward_features` (Phase 4). Covered by `tests/branches/test_ground_forward_features.py` (4 tests: single shape, batched shape, golden parity vs manual feature + per-head dispatch, single-vs-batched feature parity). | `branches/ground/README.md` Phase 1 |
| **`Branch.requires: list[str]`** — each branch class declares which `Sample` fields it needs (`"bev_image"`, `"voxel_grid"`, `"camera_frames"`). `scripts/train_*.py` translate this list via `training.trainer_base.dataset_flags_from_requires` and overwrite the dataset YAML's `enable_*` flags before instantiation. `BranchTrainer.fit()` validates the first training sample against `branch.requires` (using `Sample.has_field`) — a missing field raises a clear `ValueError` instead of silently emitting empty data and failing later in autograd. Ground branch declares `["bev_image"]`; aerial declares `["voxel_grid"]` (full forward lit up in Phase 4); camera will declare `["camera_frames"]` in Phase 4. | ✅ | Trainer with `branch=ground_2_5d` against `enable_point_cloud: false` succeeds; trainer instantiated with a deliberately-disabled BEV / voxel grid raises `ValueError: branch '<name>' requires [...] but DatasetConfig has the matching enable_* flag disabled`. Covered by `tests/branches/test_branch_requires.py` (13 tests: happy path, error path, `Sample.has_field` semantics). | `data/README.md`, `training/README.md` |
| **Update head registry naming** — keys become `head:<element_type>:<class>` rather than `<branch>:<head>`. E.g. `head:lane_marking:solid` instead of `ground_2_5d:marking_line_classifier:solid`. | ✅ | PR-3c (landed) — `configs/branches/ground.yaml > enabled_heads:` and `configs/pipeline.yaml > heads:` use the `head:<element_type>:<class>` keys directly (path was `configs/training/train_ground.yaml` pre-PR-4). The legacy `<branch>:<head>` keys + the `_LEGACY_HEAD_NAME_TO_NEW_KEY` translation table on `GroundBranch` are gone. | `core/registry.py` (no API change, just key conventions) |

### Phase 4 — Aerial + Camera branches plug into the scaffold

Both branches conform to the `Branch.forward_features(sample) -> Tensor` contract established in Phase 1, and declare their `requires` (also from Phase 1 — e.g. aerial sets `requires=["voxel_grid"]`, camera sets `requires=["camera_frames"]`). The heads from Phase 1 already exist and gain access to richer features when these land.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Aerial branch implements `forward_features`** — voxel encoder + 3D U-Net land here. | ⬜ | `AerialBranch.forward_features(sample)` returns the documented voxel feature volume | `branches/aerial/README.md` Phase 4 |
| **Camera branch implements `forward_features`** — 2D image backbone (ResNet50 / ViT-B), camera-frame loader, intrinsics/extrinsics handling. | ⬜ | `CameraBranch.forward_features(sample)` returns the documented per-camera feature tensor | `branches/camera/README.md` Phase 4 |
| **`attend_to` flips on multi-modal heads** — `traffic_sign`, `traffic_light`, `pole` → `[aerial, camera]`; `lane_marking`, `curbs`, `marking_polygon` → `[ground, camera]`; `road_topology` → `[ground, aerial]`. Per-head config YAMLs updated. | ⬜ | Smoke test verifies queries cross-attend to the expected modalities; per-class F1 on ground-only baseline retained as a regression check | `branches/aerial/README.md` Phase 4, `branches/camera/README.md` Phase 4 |
| **Aerial / camera branches set `requires`** — `AerialBranch.requires = ["voxel_grid"]`, `CameraBranch.requires = ["camera_frames"]`. The Phase 1 trainer auto-config picks these up automatically; aerial training against `enable_point_cloud: false` now raises a clear `ValueError`. | ⬜ | Aerial / camera classes have the attribute; the Phase 1 happy-path / error tests extend to cover them. | `data/README.md`, `training/README.md` |
