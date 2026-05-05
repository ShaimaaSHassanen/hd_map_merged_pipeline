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
6. **Tests, docs, and code move together.** Every change to `src/` should ship in the same commit / PR as (a) updates to the relevant section README and (b) updated or new tests under `tests/`. Use the `doc-keeper` agent to sync READMEs and the `test-keeper` agent to sync tests — both run before merge. Section READMEs are the spec; tests are the verification of the spec.

## Style

- Conda-only env (`environment.yml`); no `pyproject.toml`. Imports resolve because `conftest.py` adds `src/` to `sys.path` for tests and each script in `scripts/` does its own 2-line bootstrap. In Docker, `PYTHONPATH=/app/src`.
- Match Python 3.11. Type hints throughout. Pydantic for data validation at IO boundaries; dataclasses internally.
- Comments only when the *why* isn't obvious from the code. No docstring boilerplate.
- Keep files focused. Per-element heads and per-format exporters live one-per-file.
- Top-level package layout: subfolders live directly under `src/` (`core/`, `loaders/`, `data/`, `branches/`, …). Note `loaders/` (not `io/`) — the latter would shadow Python's stdlib `io` module.

## Common workflows

| Task | Command |
|---|---|
| Activate env | `conda activate hdmp` |
| Run all tests | `pytest` |
| Smoke-test data layer | `python scripts/prepare_dataset.py --config configs/dataset/3dhd_cityscenes.yaml --limit 5` |
| Train 2.5D branch | `python scripts/train_2_5d.py --config configs/training/train_2_5d.yaml` |
| Train 3D branch | `python scripts/train_3d.py --config configs/training/train_3d.yaml` |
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

## Implementation status

Foundation is complete. Branch model code (`forward` / `compute_loss` in `branches/2_5d/branch.py` and `branches/3d/branch.py`) is intentionally `NotImplementedError`. The per-branch READMEs describe exactly what to fill in.
