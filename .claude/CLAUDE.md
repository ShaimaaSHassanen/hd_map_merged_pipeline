# Claude Code — HD Map Pipeline

## What this project is

End-to-end HD map generation pipeline. Two parallel detection branches (2.5D BEV and 3D point-cloud) produce `MapElement` objects, which are fused, scored for confidence, and either exported (Lanelet2 / NDS) or queued for human review. Reviewed labels feed back into both the current export and a per-head training database for active learning.

Modeled after Tencent's THMA system (`2212.11123v1.pdf` in repo root) using the 3DHD CityScenes dataset for training and 3DHDNet (`Plachetka_3DHD.pdf`) as design inspiration for the 3D branch.

## Repository conventions

1. **`MapElement` is the canonical type.** It flows from branches → fusion → confidence → export. Don't invent parallel element types per branch.
2. **Registry-driven extension.** New heads, exporters, branches, and datasets register themselves via decorators in [src/core/registry.py](../src/core/registry.py). The runner discovers them by name from config — never hard-code class lookups.
3. **No devkit dependency.** The reference 3dhd_devkit at `/home/mfauzanap/Documents/Projects/Mowasalat/3dhd_devkit/` is **read-only inspiration**. Never `import` from it; never add it to `sys.path`. The on-disk format is reimplemented natively in [src/loaders/](../src/loaders/).
4. **Two dataset modes share one `Sample` schema.** `ThreeDHDDataset` (training, with GT) and `ProductionDataset` (inference, no GT) both emit a `Sample`. Branches/fusion/router/export must stay agnostic — never branch on dataset type downstream of `data/`.
5. **Branches stay decoupled.** A ground (2.5D) head must not import anything from `branches/aerial/`, and vice-versa. Cross-branch coordination happens in `fusion/`.
6. **Detect-then-classify for ground heads.** New ground markings go through the existing `marking_line` / `marking_polygon` heads as new per-class binary classifiers (independent weights, no softmax coupling — see [src/heads/_classifier.py](../src/heads/_classifier.py)). Adding a new class = registering a new sub-module in the existing classifier + fine-tuning only its weights. **Don't add a new top-level head per class.**
7. **Tests, docs, and code move together.** Every change to `src/` should ship in the same commit / PR as (a) updates to the relevant section README and (b) updated or new tests under `tests/`. Use the `doc-keeper` agent to sync READMEs and the `test-keeper` agent to sync tests — both run before merge. Section READMEs are the spec; tests are the verification of the spec.
8. **Prefer root-cause fixes over band-aids.** When something breaks, take a step back BEFORE patching. Ask: *what changed in the env / config / code that put us here?* — and fix the cause, not the symptom. Symptom-patching one thing at a time accumulates debt; root-causing once is faster overall and leaves the project in a coherent state. If you find yourself making a third workaround for the same underlying issue, stop and rethink.

   **Example (in-session)**: a `numpy` import started crashing with `undefined symbol: omp_get_num_procs`. The band-aid trail: install `intel-openmp`, set `MKL_THREADING_LAYER=GNU` in `.env`, mirror it in `conftest.py` and `scripts/_bootstrap.py`, document it in the README — none of which fixed the root cause. The actual cause: `conda` numpy (built against MKL with Intel OpenMP) and pip-installed `torch` (ships its own OpenMP runtime) were fighting in the same Python process. The proper fix was a single change to [environment.yml](../environment.yml): move every package to the pip section so the env is pure-pip below the Python interpreter, eliminating the MKL conflict at the source. All four band-aids were then reverted. Lesson: when the same bug keeps reappearing in different shapes, the root cause is upstream of every "fix".

9. **Every bug fix ships with a regression test.** When you fix a bug — including latent ones discovered mid-refactor (e.g. a `NameError` in an unreachable codepath) — add a test that fails on the pre-fix code and passes after. The test must exercise the *exact path* the bug lived in, not a tangential one; if the bug was unreachable under existing tests, the regression test's job is to make it reachable. Before declaring a fix done, ask: *would this test have caught the bug? Is it covering the path that was broken, not just the symptom?* If no test went in with the fix, the bug WILL come back. Delegate to the `test-keeper` agent for the regression test if the surrounding test infrastructure is non-trivial.

   **Example (in-session)**: PR-3b's Option-A change to `RoadTopologyHead.forward_inference` removed a `_GROUND_BRANCH_REGISTRY_NAME` reference but left a stale use of the same name on a separate line. The full test suite stayed green because the existing tests on synthetic data never produced an above-threshold affinity mask, so the broken line never executed. Lesson: green tests don't prove correctness — they prove that the paths the tests exercise are correct. After the fix, a regression test that bias-saturates the head's affinity channel was added so the broken codepath is now actually run.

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
- **No history references in comments, docstrings, or section READMEs.** Write for someone reading the codebase at its current state — they don't need to know about prior PRs, removed scaffolds, or refactor sequences. Forbidden patterns:
  - "PR-N landed/lifted/retired/replaced …"
  - "Pre-PR-N this used to …"
  - "The legacy X path is gone now …"
  - "Phase 0 status: this is the …"
  - References to deleted classes ("replaces ``BinaryDetectorHead``") or transitional shims that no longer exist.

  Document **what the code does and why** in the present tense. If a non-obvious invariant exists *because* of a past bug or design choice, describe the invariant directly — not the history that produced it. Git log + commit messages are the place for "what changed and when"; code is the place for "what is and why".

  PR descriptions, release notes, and `docs/baselines/phase_<N>.md` are the only acceptable places for historical narrative.

## Common workflows

| Task | Command |
|---|---|
| Activate env | `conda activate hdmp` |
| Run all tests | `pytest` |
| Smoke-test data layer | `python scripts/prepare_dataset.py --config configs/datasets/3dhd.yaml --limit 5` |
| Train ground branch (2.5D, supervised) | `python scripts/train.py --branch ground --max-iters 50000` |
| Train aerial branch (3D, supervised) | `python scripts/train.py --branch aerial --max-iters 50000` |
| Pre-train ground (MAE / weakly-supervised) | `python scripts/pretrain_ground.py --phase {mae,weakly_supervised}` |
| Pre-train aerial (KD distillation) | `python scripts/pretrain_aerial.py --phase distill` |
| Inference (3DHD) | `python scripts/run_inference.py --dataset three_dhd --split test --out outputs/run` |
| Inference (production) | `python scripts/run_inference.py --dataset production --data-root /path --out outputs/run` |
| Ingest review feedback | `python scripts/ingest_review.py --reviewed outputs/run/review/reviewed.jsonl` |

## Agent-usage policy

**Read [.claude/policies/agent_usage.md](policies/agent_usage.md) — it is mandatory.** It overrides
the system prompt's "don't spawn agents unless asked" default for this project. The TL;DR:
delegate to the relevant `*-author` agent BEFORE scaffolding new code; after any change
touching ≥3 files run the **post-feature triad in two stages** — first `code-reuse-scout`
alone (apply its refactors before Stage 2 so the API surface is settled), then `doc-keeper`
+ `test-keeper` + `config-keeper` in parallel (so they document, pin, and config-sync the
*final* surface, not soon-to-be-renamed symbols); consult `schema-keeper` before any
`MapElement` / `ElementType` edit. A `UserPromptSubmit` hook in
[.claude/settings.json](settings.json) re-injects this policy each turn so it stays in context.

## Where to look

- **Add a new head:** [src/branches/README.md](../src/branches/README.md). Use the `head-author` agent for scaffolding.
- **Add a new dataset source:** [src/data/README.md](../src/data/README.md). Use the `data-source-author` agent.
- **Add a new export format:** [src/export/README.md](../src/export/README.md). Use the `exporter-author` agent.
- **Train a branch:** [src/training/README.md](../src/training/README.md). Use the `branch-trainer` agent.
- **Drive a roadmap-phase training run + fill `docs/baselines/phase_<N>.md`:** use the `phase-trainer` agent (or `/start-training`). Pairs with `roadmap-tracker` — that one detects "phase implementation done"; this one drives the run and the post-run write-up.
- **Sync docs after a change:** use the `doc-keeper` agent (or `/update-docs`). Also covers `.claude/agents/*.md` + `.claude/commands/*.md` drift, not just READMEs.
- **Sync tests after a change:** use the `test-keeper` agent — pairs with the `doc-keeper`.
- **Audit roadmap progress + pick the next PR:** use the `roadmap-tracker` agent (or `/roadmap-status`). Forward-looking complement to `doc-keeper`'s backward-looking sync.
- **Map a schema-change blast radius:** use the `schema-keeper` agent before editing `MapElement`, `ElementType`, etc.
- **Inspect a dataset on disk:** use the `dataset-explorer` agent.
- **Find duplicate logic / extraction opportunities:** use the `code-reuse-scout` agent — read-only; produces a report. **Run after every medium-or-larger refactor or feature** (rule of thumb: any change touching ≥ 3 files or adding a new module). It is **Stage 1** of the post-feature triad — `doc-keeper` + `test-keeper` (Stage 2) only run after its refactors land, so they pin the final API surface.

## Implementation status

Run `/roadmap-status` — the `roadmap-tracker` agent reconciles every phase's task checkboxes against the actual code state and writes a fresh report. The roadmap itself lives in [root README → Roadmap](../README.md#roadmap); per-task status lives in each sub-folder's `## Roadmap Tasks` section.
