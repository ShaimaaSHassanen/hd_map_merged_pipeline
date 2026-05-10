# `scripts/` — CLI entry points

Each script imports `_bootstrap` first. `_bootstrap.py` does three things, in order:

1. Adds `src/` to `sys.path` so imports resolve without `pip install -e .`.
2. Sets `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (via `os.environ.setdefault`) — reduces CUDA allocator fragmentation and is load-bearing on small (≤ 8 GB) GPUs where the default allocator can OOM with free memory still on the device. Cheap to set unconditionally; no effect on CPU-only runs.
3. Loads `<repo_root>/.env` into `os.environ` (without overriding pre-set vars) so configs that interpolate `${oc.env:HD_MAP_…}` resolve. Uses `python-dotenv` when available; falls back to a tiny KEY=VALUE parser otherwise.

In Docker set `PYTHONPATH=/app/src` and inject env vars at runtime — both step 1 and step 3 are no-ops there.

## Available scripts

| Script | Purpose | Example |
|---|---|---|
| [prepare_dataset.py](prepare_dataset.py) | Sanity-check IO + transforms by loading N samples | `python scripts/prepare_dataset.py --config configs/datasets/3dhd.yaml --limit 5` |
| [train.py](train.py) | Unified supervised training (`--branch ground` runs the supervised phase; `--branch aerial` runs the teacher phase). Composes `configs/training.yaml` + `configs/branches/<branch>.yaml` + `configs/datasets/3dhd.yaml` + each enabled head's config | `python scripts/train.py --branch ground --phase phase_b_dn --max-iters 50000` |
| [pretrain_ground.py](pretrain_ground.py) | Branch-specific ground pre-training curricula (`--phase mae` / `weakly_supervised`). For supervised training use `train.py`. | `python scripts/pretrain_ground.py --phase mae --max-iters 20000` |
| [pretrain_aerial.py](pretrain_aerial.py) | Branch-specific aerial pre-training (`--phase distill`, KD distillation). For supervised training use `train.py`. | `python scripts/pretrain_aerial.py --phase distill --max-iters 30000` |
| [train_head.py](train_head.py) | Per-head fine-tune from review feedback | `python scripts/train_head.py --config configs/training/finetune_head.yaml` |
| [run_inference.py](run_inference.py) | Run pipeline → export Lanelet2 + NDS. Reads `configs/pipeline.yaml` (which uses `includes:` to compose its dataset config) | `python scripts/run_inference.py --dataset production --data-root /path --out outputs/run_002` |
| [evaluate.py](evaluate.py) | Load a trained branch checkpoint, run inference per sample over a 3DHD val/test split, print per-`kind` PR/RE/F1 (`f1/<kind>`) + per-`relation_type` topology-edge metrics (`f1/topology_<relation_type>`) plus raw GT counts. Uses `training.metrics` (`per_class_pr_re_f1` + `topology_edge_pr_re_f1` + `aggregate_metric_dicts`). | `python scripts/evaluate.py --config configs/branches/ground.yaml --split val --limit 100` |
| [ingest_review.py](ingest_review.py) | Re-ingest reviewed JSONL → patch export + training DB | `python scripts/ingest_review.py --reviewed outputs/run_001/review/reviewed.jsonl --export-dir outputs/run_001/export --training-db outputs/run_001/training_db/labels.jsonl` |
| [visualize_inference.py](visualize_inference.py) | Render `<run_dir>/review/queue.jsonl` + the Lanelet2 export over the dataset's BEV image (per-sample, grid, UTM-only fallback, or single-canvas stitched-BEV global view). Color-coded per `attributes["kind"]` (falls back to per-`ElementType` color). Modes: `--sample-id <id>` / `--grid N` / `--no-bev` / `--global-bev` (stitches every sample's BEV into one canvas with aggregated `MapElement`s drawn on top — pairs with `aggregation.enabled: true`). Reads the `dataset:` block from `--pipeline-config` (default `configs/pipeline.yaml`); writes PNG with `--out`, otherwise calls `plt.show()`. | `python scripts/visualize_inference.py outputs/run_001 --grid 9 --out viz.png` |

## Common flags

- `--branch <name>` (`train.py`): which branch to train (`ground` / `aerial`). Picks the matching `configs/branches/<branch>.yaml`.
- `--branch-config <path>` (`train.py`): override the default branch architecture YAML.
- `--dry-run` (training scripts): builds dataset/model/optimizer but bails before model-forward — used to smoke-test the plumbing without hitting `NotImplementedError` in branch code.
- `--max-iters N` (training scripts): cap the training loop to N steps — for quick smoke runs. Wins over `trainer.max_iters` in the YAML.
- `--phase <name>` (`train.py`, `run_inference.py`, `evaluate.py`): roadmap-phase label that selects the `<runs_dir>/<phase>/` subfolder. Falls back to `$HD_MAP_PHASE`, then to the YAML's `phase` (default `current`). On `train.py` the new run lands in this phase; on inference / eval, prior runs are discovered here.
- `--run-name <name>` (`train.py`): override the default UTC-timestamp `<run_name>` for this training run. Useful for named experiments.
- `--resume-from <latest|none|name>` (`train.py`): pick the prior run whose checkpoints cold-start this run. `latest` (default) picks the most recent prior run with `.pt` files in the same phase; `none` forces a cold start; any other string is treated as an explicit `<run_name>`.
- `--no-resume` (`train.py`): shorthand for `--resume-from none`.
- `--from-run <name>` (`run_inference.py`, `evaluate.py`): pick a specific `<run_name>` under the resolved phase. Defaults to the latest run with `.pt` files in the phase.
- `--checkpoint-dir <path>` (`run_inference.py`) / `--ckpt-dir <path>` (`evaluate.py`): direct path to a checkpoint directory; bypasses `--phase` / `--from-run`. Useful for ad-hoc mix-and-match per-class checkpoint dirs.
- `--max-samples N` (`run_inference.py`): cap samples processed.
- `--limit N` (`evaluate.py`): cap samples evaluated.

## Conventions

- All scripts are non-zero-exit on uncaught exceptions; `0` on success.
- Configs use OmegaConf — `${oc.env:VAR,default}` resolves env vars at load time. Every `oc.env` interpolation returns a **string**, so YAML booleans round-trip through `core.config.as_bool` before reaching `TrainerConfig` — `bool("false")` would otherwise be `True` and silently flip the intended setting. The same module exposes `core.config.load_config(path)` for `includes:`-aware composition.
- Per-box training overrides live in `.env` (auto-loaded by `_bootstrap`): `HD_MAP_DEVICE`, `HD_MAP_MIXED_PRECISION`, `HD_MAP_RUNS_DIR` (per-run root), `HD_MAP_PHASE` (default phase label), plus the dataset / output paths. See [.env.example](../.env.example) for the full list.
- Training scripts auto-derive the dataset's `enable_bev` / `enable_voxelization` / `enable_point_cloud` flags from the branch's `Branch.requires` list (via `training.trainer_base.dataset_flags_from_requires`) and overwrite the YAML before instantiating the dataset. A YAML that left the flag unset still works for a branch that requires the corresponding field. See [branches/README.md](../src/branches/README.md#branchrequires--declared-data-dependencies).
- Inference outputs land under `outputs/<run_id>/` by convention; per-training-run artifacts (checkpoints + TB events) land under `<HD_MAP_RUNS_DIR>/<phase>/<run_name>/{checkpoints, tb}/` — categorized as `checkpoints/<category>/<name>.{pt,best.pt,json}` (see [training/README.md#checkpoint-conventions](../src/training/README.md#checkpoint-conventions)).
