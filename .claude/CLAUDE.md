# Claude Code — HD Map Pipeline

## What this project is

End-to-end HD map generation pipeline. Two parallel detection branches (2.5D BEV and 3D point-cloud) produce `MapElement` objects, which are fused, scored for confidence, and either exported (Lanelet2 / NDS) or queued for human review. Reviewed labels feed back into both the current export and a per-head training database for active learning.

Modeled after Tencent's THMA system (`2212.11123v1.pdf` in repo root) using the 3DHD CityScenes dataset for training and 3DHDNet (`Plachetka_3DHD.pdf`) as design inspiration for the 3D branch.

## Repository conventions

1. **`MapElement` is the canonical type.** It flows from branches → fusion → confidence → export. Don't invent parallel element types per branch.
2. **Registry-driven extension.** New heads, exporters, branches, and datasets register themselves via decorators in [src/core/registry.py](../src/core/registry.py). The runner discovers them by name from config — never hard-code class lookups.
3. **No devkit dependency.** The reference 3dhd_devkit at `/home/mfauzanap/Documents/Projects/Mowasalat/3dhd_devkit/` is **read-only inspiration**. Never `import` from it; never add it to `sys.path`. The on-disk format is reimplemented natively in [src/loaders/](../src/loaders/).
4. **Two dataset modes share one `Sample` schema.** `ThreeDHDDataset` (training, with GT) and `ProductionDataset` (inference, no GT) both emit a `Sample`. Branches/fusion/router/export must stay agnostic — never branch on dataset type downstream of `data/`.
5. **Branches stay decoupled.** A 2.5D head must not import anything from `branches/3d/`, and vice-versa. Cross-branch coordination happens in `fusion/`.
6. **Detect-then-classify for ground heads.** New ground markings go through the existing `marking_line_*` / `marking_polygon_*` heads as new per-class binary classifiers (independent weights, no softmax coupling — see [branches/ground/heads/_classifier.py](../src/branches/ground/heads/_classifier.py)). Adding a new class = registering a new sub-module in the existing classifier + fine-tuning only its weights. **Don't add a new top-level head per class.**
7. **Tests, docs, and code move together.** Every change to `src/` should ship in the same commit / PR as (a) updates to the relevant section README and (b) updated or new tests under `tests/`. Use the `doc-keeper` agent to sync READMEs and the `test-keeper` agent to sync tests — both run before merge. Section READMEs are the spec; tests are the verification of the spec.

## Style

- Conda-only env (`environment.yml`); no `pyproject.toml`. Imports resolve because `conftest.py` adds `src/` to `sys.path` for tests and each script in `scripts/` does its own 2-line bootstrap. In Docker, `PYTHONPATH=/app/src`.
- Match Python 3.11. Type hints throughout. Pydantic for data validation at IO boundaries; dataclasses internally.
- Keep files focused. Per-element heads and per-format exporters live one-per-file.
- Top-level package layout: subfolders live directly under `src/` (`core/`, `loaders/`, `data/`, `branches/`, …). Note `loaders/` (not `io/`) — the latter would shadow Python's stdlib `io` module.

### Comments and docstrings

- **Default to no inline comments.** Well-named identifiers + types do the talking.
- **Prefer docstrings on functions/classes.** Hover-info beats inline narration. One concise paragraph at the top of each non-trivial public function or class. Skip docstrings on trivial getters / dunder methods / one-line helpers.
- **When you do need an inline comment, use a single `#` line** explaining the *why* (a non-obvious constraint, a workaround, a subtle invariant). Don't restate what the code already says.
- **No multi-line section banners.** Don't write things like:
  ```python
  # ---------------------------------------------------------------
  # Single-sample inference (the runner calls this per sample)
  # ---------------------------------------------------------------
  ```
  If a method's purpose isn't already clear from its name + docstring, fix the name or the docstring — don't add a banner. Reviewers can fold/grep methods; they don't need ASCII section dividers.
- **Don't write narration around code edits** ("# Step 1: …", "# Step 2: …"). The structure of the function makes the steps obvious.

## Common workflows

| Task | Command |
|---|---|
| Activate env | `conda activate hdmp` |
| Run all tests | `pytest` |
| Smoke-test data layer | `python scripts/prepare_dataset.py --config configs/dataset/3dhd_cityscenes.yaml --limit 5` |
| Train ground branch (2.5D) | `python scripts/train_ground.py --config configs/training/train_ground.yaml` |
| Train aerial branch (3D) | `python scripts/train_aerial.py --config configs/training/train_aerial.yaml` |
| Inference (3DHD) | `python scripts/run_inference.py --dataset three_dhd --split test --out outputs/run` |
| Inference (production) | `python scripts/run_inference.py --dataset production --data-root /path --out outputs/run` |
| Ingest review feedback | `python scripts/ingest_review.py --reviewed outputs/run/review/reviewed.jsonl` |

## Where to look

- **Add a new head:** [src/branches/README.md](../src/branches/README.md). Use the `head-author` agent for scaffolding.
- **Add a new dataset source:** [src/data/README.md](../src/data/README.md). Use the `data-source-author` agent.
- **Add a new export format:** [src/export/README.md](../src/export/README.md). Use the `exporter-author` agent.
- **Train a branch:** [src/training/README.md](../src/training/README.md). Use the `branch-trainer` agent.
- **Sync docs after a change:** use the `doc-keeper` agent (or `/update-docs`).
- **Sync tests after a change:** use the `test-keeper` agent — pairs with the `doc-keeper`.
- **Map a schema-change blast radius:** use the `schema-keeper` agent before editing `MapElement`, `ElementType`, etc.
- **Inspect a dataset on disk:** use the `dataset-explorer` agent.
- **Find duplicate logic / extraction opportunities:** use the `code-reuse-scout` agent — read-only; produces a report. **Run after every medium-or-larger refactor or feature** (rule of thumb: any change touching ≥ 3 files or adding a new module). Pairs with `doc-keeper` and `test-keeper` as the standard post-feature triad.

## Implementation status

The 2.5D ground branch supervised loop is wired end-to-end (SegFormer backbone + 5 heads with
detect-then-classify + target rasterizer + per-head losses). `GroundBranch.forward` (single
sample), `forward_batch` (dense BEV stack), and `compute_loss_batch` (per-batch target
rasterization + per-head losses) all work; gradient flow is verified by smoke tests on synthetic
data. Pending: `BranchTrainer.fit` still loops per-sample inside the batch loop (should call
`compute_loss_batch` directly); `GroundTrainer.validate` is empty; no real smoke train on 3DHD
has run yet. The 3D aerial branch (`branches/aerial/`) is still skeleton — its `forward` /
`compute_loss` raise `NotImplementedError`. MAE / weakly-supervised pre-training phases are also
pending.
