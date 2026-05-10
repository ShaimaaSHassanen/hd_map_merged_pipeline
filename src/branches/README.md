# `branches/` — detection branches and modular per-element heads

Two reference branches:

| Registry name | Path | Domain | Backbone (planned) | Heads |
|---|---|---|---|---|
| `ground_2_5d` | [ground/](ground/) | Ground elements (2.5D BEV) | SegFormer + MAE pre-train + weakly-supervised fine-tune; query-based detect-then-classify-in-one-head with per-class independent weights | `head:curb`, `head:marking_line`, `head:marking_polygon`, `head:road_topology` |
| `aerial_3d` | [aerial/](aerial/) | Aerial / vertical elements (3D PC) | Voxel encoder + 3D U-Net + knowledge distillation | `traffic_sign`, `pole`, `construction` |

> Directory names are `ground/` and `aerial/` (not `2_5d/` and `3d/`) because Python identifiers can't start with a digit. The branch *registry names* (`ground_2_5d`, `aerial_3d`) preserve the dimensionality for clarity in configs and logs.

The ground branch's `forward_features` / `forward_features_batch` are wired end-to-end (SegFormer backbone produces features; per-head `QueryHead.compute_loss` owns the loss bodies). The aerial branch's `forward_features` still raises `NotImplementedError` — see each branch's README for status and the implementation plan.

## Branch / Head ABCs

[base.py](base.py) defines the contract:

```python
class Branch(nn.Module):
    name: str
    modality: str = ""                                                    # short alias used as features_per_branch key
    requires: list[str] = []                                              # Sample fields the branch reads
    def forward_features(self, sample: Sample) -> Tensor: ...             # ABSTRACT — native-space features
    def named_components(self) -> Iterator[tuple[str, str, nn.Module]]: ...  # trainable-component contract

class QueryHead(nn.Module):                                               # only head ABC
    name: str
    output_element_types: tuple[ElementType, ...]
    attend_to: list[str] = ["ground"]                                     # modalities the head's queries cross-attend to
    requires_branch_features: bool = True                                  # False on self-contained heads (own encoder); gates branch backbone forward
    def forward_inference(self, features_per_branch: dict[str, Tensor], sample) -> list[MapElement]: ...
    def compute_loss(self, features_per_branch: dict[str, Tensor], samples: list[Sample]) -> Tensor: ...
    def freeze_all_except_class(self, class_name: str) -> None: ...        # active-learning hook
    def _require_gt_batch(self, samples) -> None: ...                      # shared GT-validation hook every concrete compute_loss calls

class Head(nn.Module): pass                                               # placeholder — kept only so the aerial heads under branches/aerial/heads/ keep importing until Phase 1
```

`Branch` is a pure feature extractor — no head registry, no default `forward()` shim, no per-branch `compute_loss`. `QueryHead` is the only head ABC; the minimal `Head` placeholder stays only so the aerial heads under [`branches/aerial/heads/`](aerial/heads/) keep importing until Phase 1 migrates them to `QueryHead` equivalents in [src/heads/](../heads/README.md) — don't add new subclasses.

`forward_features` is the abstract method concrete branches implement; it returns the
branch's native-space feature tensor. The pipeline runner ([pipeline/runner.py](../pipeline/runner.py))
and the trainer both call `forward_features` (single-sample) / `forward_features_batch`
(batched) once per branch, package the results as a
`features_per_branch: dict[str, Tensor]` keyed by each branch's `modality` (via the shared
`branches.base.modality_key(branch)` helper), and dispatch that dict to the top-level heads
listed in `pipeline.yaml > heads:` (runner) or `top_level_components["heads"]` (trainer).
Each head's `SourceInfo.branch` is post-stamped to the branch whose modality first appears in
the head's `attend_to`.

### `Branch.modality` — modality alias decoupled from registry name

Each concrete branch sets `modality: str` to the short alias used as a key in
`features_per_branch` and matched against `QueryHead.attend_to` lists.
`GroundBranch.modality = "ground"`, `AerialBranch.modality = "aerial"`. This keeps modality
identity decoupled from the registry name (e.g. `GroundBranch.name = "ground_2_5d"` but
`modality = "ground"`) so head `attend_to` lists stay readable. The
`branches.base.modality_key(branch)` helper falls back to `self.name` when `modality` is
empty (used by both the runner's `_dispatch_feature_centric` and the trainer's
`_features_per_branch_batch`), but concrete branches should set it explicitly. Heads receive
`dict[str, Tensor]`, locking in the multi-modal dispatch shape ahead of the additional
branches landing inside Phase 1.

### `QueryHead.requires_branch_features` — gate the branch backbone forward

Defaults to `True` — DETR-style heads cross-attend to backbone features and need them to
run. A head that owns its own encoder (the SegFormer-based [`UnifiedSegHead`](../heads/unified_seg.py))
sets it to `False` and ignores `features_per_branch` entirely. When *every* enabled head
sets `False`, the trainer / runner skips `branch.forward_features(_batch)` for that branch —
the dominant per-step cost on the ground branch — and `features_per_branch` arrives empty
at every head. This is the speed lever for unified-seg-only configurations (≈50% faster
per step in that mode).

The two duck-typed helpers in [base.py](base.py) keep the gate consistent across every
dispatch site (trainer's `_features_per_branch_batch`, `compute_batch_losses`,
`_predict_one_sample`; runner's `_dispatch_feature_centric`):

| Helper | Returns | Used by |
|---|---|---|
| `head_requires_branch_features(head)` | `getattr(head, "requires_branch_features", True)` | The "should we even run the backbone?" check before `forward_features(_batch)` |
| `head_can_run(head, features_per_branch)` | `True` if the head doesn't need features OR at least one of its `attend_to` modalities is present | Per-head dispatch gate; combines the `requires_branch_features` exemption with the existing `attended_modalities` check so a self-contained head with empty `features_per_branch` is **not** silently skipped |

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

`named_components()` yields `(category, name, module)` triples for every trainable component a branch *owns* — today just the backbone. The default impl yields `("backbones", self.name, self.backbone)` when `self.backbone` exists; concrete branches with multiple parameter-bearing modules override.

Heads, fusion, and decoders are **not** owned by branches — they're top-level and live in the trainer's `top_level_components: dict[str, dict[str, nn.Module]]`. `training.trainer_base.iter_trainable_components(branch, top_level_components)` is the shared walk both the trainer and non-trainer callers (eval, export, future per-component freeze) use. Saved checkpoints land at `<ckpt_dir>/<category>/<name>.{pt,best.pt,json}`. See [training/README.md#checkpoint-conventions](../training/README.md#checkpoint-conventions).

### Branch instantiation — single source of truth

Both the trainer and the inference runner construct branches through `training.setup`:

| Helper | Caller | Input |
|---|---|---|
| `build_branch_from_config_dict(branch_cfg)` | `training.setup.build_trainer` | Already-parsed `configs/branches/<branch>.yaml` dict |
| `build_branch_from_name(registry_name)` | `pipeline.runner.build_runner_from_config` | Registry name (e.g. `"ground_2_5d"`); resolves the matching yaml first |
| `resolve_branch_config_path(registry_name)` | both helpers | Walks `configs/branches/*.yaml`, matches on the inner `name:` field (file stems and registry names diverge: `ground.yaml` vs `ground_2_5d`) |

Every architecture kwarg the YAML carries (`backbone_variant`, `bev_crop_size_px`, `backbone_pretrained`, …) is forwarded verbatim to `BranchCls(**kwargs)`; only `name` and `enabled_heads` are stripped. Training and inference therefore see identical architectures from the same yaml — required for checkpoints to load cleanly across the two paths.

## Conventions

1. **Heads are one-per-file.** Each new head lives at [`src/heads/<head_name>.py`](../heads/README.md) and registers itself with `@register_head("head:<element_type>[:<class>]")`.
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

This section tracks work that lives in `branches/` but is cross-branch — primarily the Phase 1 refactor that moves heads out of per-branch packages into a top-level cross-modal [`src/heads/`](../heads/README.md) package (sibling to `src/branches/`), and the Phase 1 wiring of aerial + camera as feature extractors. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 1 — Cross-modal heads scaffold (per-branch heads → per-element-type heads)

The "heads belong to a branch" model is wrong for multi-modal detection. A lane-marking head needs ground BEV (where markings are visible top-down) AND camera RGB (where color is recoverable). A traffic-sign head needs aerial 3D (3D position) AND camera RGB (face content). Bolting cross-branch coordination onto the current per-branch hierarchy means every head reaches into other branches' internals — that's worse than the current state.

**The refactor**: heads move from `branches/<branch>/heads/` to a top-level [`src/heads/`](../heads/README.md) package (sibling to `src/branches/`, not nested under it — heads can't import from `branches/` per CLAUDE.md rule 5). Each head declares which branch features its queries cross-attend to (`attend_to: list[str]`). Branches become pure feature extractors.

**Single-modality at this point.** Phase 1 lays the infrastructure — only ground is wired today, so every head's `attend_to` is `["ground"]` until aerial + camera land within the same phase and flip the lists.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **`QueryHead` ABC** in `branches/base.py` — fields: `name`, `output_element_types`, `attend_to`, `freeze_all_except_class`. `forward_inference(features_per_branch, sample)` and `compute_loss(features_per_branch, samples)` take a `dict[str, Tensor]` keyed by modality. | ✅ | ABC defined; the four ground-attending heads (`head:curb`, `head:marking_line`, `head:marking_polygon`, `head:road_topology`) subclass it and live in [src/heads/](../heads/README.md). | `core` (no schema change), `fusion/README.md` Phase 1 |
| **Top-level `src/heads/` package** — file per head, organized by element type / decoder shape rather than by branch (sibling to `src/branches/` because heads can't import from `branches/`; see [src/heads/README.md](../heads/README.md)). Heads: `curbs.py`, `marking_line.py`, `marking_polygon.py`, `road_topology.py`. The aerial-/camera-only heads (`traffic_sign.py`, `traffic_light.py`, `pole.py`) land in the same phase once the corresponding branches' `forward_features` is wired. | ✅ | Package wired; concrete heads are `QueryHead` subclasses sharing `_QueryHeadScaffold` (queries + cross-attention + `QueryDecoder`) from [src/heads/_bev_bases.py](../heads/_bev_bases.py); `attend_to=["ground"]` everywhere. | `fusion/README.md` Phase 1, `branches/ground/README.md` Phase 0 |
| **Per-class fine-tune on head-local classifier weights** — `freeze_all_except_class` operates on each head's `self.classifier: PerClassClassifier` ([heads/_classifier.py](../heads/_classifier.py)) so adding / fine-tuning a class touches only its `nn.Linear`; shared queries, cross-attention, and the externally-owned geometry decoder stay frozen. | ✅ | `MarkingLineHead` / `MarkingPolygonHead` populate `self.classifier` from their `classes` list; the default `QueryHead.freeze_all_except_class` resolves it via `getattr(self, "classifier", ...)`. | `training.head_finetuner` |
| **Drop `Branch.heads` / `register_head` / `enabled_heads`** — heads live at top level under `src/heads/`; the runner / trainer dispatch features to them by `attend_to`. | ✅ | `Branch` no longer carries `register_head`, `enabled_heads`, `load_weights`, `fine_tune_head`, `heads`, or a default `forward()` shim. The trainer is feature-centric and dispatches `QueryHead.compute_loss(features_per_branch, samples)` from `top_level_components["heads"]`. | `pipeline/README.md` Phase 1, `training/README.md` Phase 1 |
| **`Branch.forward_features(sample) -> Tensor`** — only abstract method on the ABC. Each branch returns its native-space features; the runner / trainer dispatch those features to every top-level head's `forward_inference` / `compute_loss`. Ground branch implements first; aerial / camera follow within the same phase. | ✅ | `GroundBranch.forward_features(sample)` (single) + `forward_features_batch(samples)` (batched) return `(B, C, S, S)` post-decoder; aerial branch raises `NotImplementedError` until its `forward_features` lands. Covered by `tests/branches/test_ground_forward_features.py`. | `branches/ground/README.md` Phase 1 |
| **`Branch.requires: list[str]`** — each branch class declares which `Sample` fields it needs (`"bev_image"`, `"voxel_grid"`, `"camera_frames"`). `scripts/train_*.py` translate this list via `training.trainer_base.dataset_flags_from_requires` and overwrite the dataset YAML's `enable_*` flags before instantiation. `BranchTrainer.fit()` validates the first training sample against `branch.requires` (using `Sample.has_field`) — a missing field raises a clear `ValueError` instead of silently emitting empty data and failing later in autograd. Ground branch declares `["bev_image"]`; aerial declares `["voxel_grid"]` (full forward lit up later in Phase 1); camera will declare `["camera_frames"]` when it lands in Phase 1. | ✅ | Trainer with `branch=ground_2_5d` against `enable_point_cloud: false` succeeds; trainer instantiated with a deliberately-disabled BEV / voxel grid raises `ValueError: branch '<name>' requires [...] but DatasetConfig has the matching enable_* flag disabled`. Covered by `tests/branches/test_branch_requires.py` (13 tests: happy path, error path, `Sample.has_field` semantics). | `data/README.md`, `training/README.md` |
| **Head registry-key form `head:<element_type>[:<class>]`** — e.g. `head:curb`, `head:marking_line`, `head:road_topology`. The detect-then-classify pair collapses into a single key per element type since the with-classes head emits both presence and per-class logits. | ✅ | `configs/branches/ground.yaml > enabled_heads:` and `configs/pipeline.yaml > heads:` use these keys; `core/registry.py` looks them up unchanged. | `core/registry.py` (no API change, just key conventions) |

### Phase 1 — Aerial + Camera branches plug into the scaffold

Both branches conform to the `Branch.forward_features(sample) -> Tensor` contract established earlier in Phase 1, and declare their `requires` (e.g. aerial sets `requires=["voxel_grid"]`, camera sets `requires=["camera_frames"]`). The heads scaffolded earlier in Phase 1 already exist and gain access to richer features when these land.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Aerial branch implements `forward_features`** — voxel encoder + 3D U-Net land here. | ⬜ | `AerialBranch.forward_features(sample)` returns the documented voxel feature volume | `branches/aerial/README.md` Phase 1 |
| **Camera branch implements `forward_features`** — 2D image backbone (ResNet50 / ViT-B), camera-frame loader, intrinsics/extrinsics handling. | ⬜ | `CameraBranch.forward_features(sample)` returns the documented per-camera feature tensor | `branches/camera/README.md` Phase 1 |
| **`attend_to` flips on multi-modal heads** — `traffic_sign`, `traffic_light`, `pole` → `[aerial, camera]`; `lane_marking`, `curbs`, `marking_polygon` → `[ground, camera]`; `road_topology` → `[ground, aerial]`. Per-head config YAMLs updated. | ⬜ | Smoke test verifies queries cross-attend to the expected modalities; per-class F1 on ground-only baseline retained as a regression check | `branches/aerial/README.md` Phase 1, `branches/camera/README.md` Phase 1 |
| **Aerial / camera branches set `requires`** — `AerialBranch.requires = ["voxel_grid"]`, `CameraBranch.requires = ["camera_frames"]`. The trainer auto-config picks these up automatically; aerial training against `enable_point_cloud: false` raises a clear `ValueError`. | ⬜ | Aerial / camera classes have the attribute; the existing happy-path / error tests extend to cover them. | `data/README.md`, `training/README.md` |
