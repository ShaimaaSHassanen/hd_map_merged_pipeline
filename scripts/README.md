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
| [train_ground.py](train_ground.py) | Train the 2.5D branch (phases: `mae` / `weakly_supervised` / `supervised`). Composes `configs/training.yaml` + `--branch-config` + `configs/datasets/3dhd.yaml` + each enabled head's config | `python scripts/train_ground.py --branch-config configs/branches/ground.yaml --phase supervised` |
| [train_aerial.py](train_aerial.py) | Train the 3D branch (phases: `teacher` / `distill`). Same composition as `train_ground.py` | `python scripts/train_aerial.py --branch-config configs/branches/aerial.yaml --phase teacher` |
| [train_head.py](train_head.py) | Per-head fine-tune from review feedback | `python scripts/train_head.py --config configs/training/finetune_head.yaml` |
| [run_inference.py](run_inference.py) | Run pipeline → export Lanelet2 + NDS. Reads `configs/pipeline.yaml` (which uses `includes:` to compose its dataset config) | `python scripts/run_inference.py --dataset production --data-root /path --out outputs/run_002` |
| [evaluate.py](evaluate.py) | Load a trained branch checkpoint, run inference per sample over a 3DHD val/test split, print per-`kind` PR/RE/F1 (`f1/<kind>`) + per-`relation_type` topology-edge metrics (`f1/topology_<relation_type>`) plus raw GT counts. Uses `training.metrics` (`per_class_pr_re_f1` + `topology_edge_pr_re_f1` + `aggregate_metric_dicts`). | `python scripts/evaluate.py --branch-config configs/branches/ground.yaml --split val --limit 100` |
| [ingest_review.py](ingest_review.py) | Re-ingest reviewed JSONL → patch export + training DB | `python scripts/ingest_review.py --reviewed outputs/run_001/review/reviewed.jsonl --export-dir outputs/run_001/export --training-db outputs/run_001/training_db/labels.jsonl` |

## Common flags

- `--branch-config <path>` (training scripts): the branch architecture YAML (default `configs/branches/<branch>.yaml`). The script composes it with `configs/training.yaml`, `configs/datasets/3dhd.yaml`, and each enabled head's config.
- `--dry-run` (training scripts): builds dataset/model/optimizer but bails before model-forward — used to smoke-test the plumbing without hitting `NotImplementedError` in branch code.
- `--max-iters N` (training scripts): cap the training loop to N steps — for quick smoke runs. Wins over `trainer.max_iters` in the YAML.
- `--max-samples N` (`run_inference.py`): cap samples processed.
- `--limit N` (`evaluate.py`): cap samples evaluated.
- `--ckpt-dir <path>` (`evaluate.py`): override `trainer.ckpt_dir` from the config.

## Conventions

- All scripts are non-zero-exit on uncaught exceptions; `0` on success.
- Configs use OmegaConf — `${oc.env:VAR,default}` resolves env vars at load time. Every `oc.env` interpolation returns a **string**, so YAML booleans round-trip through `core.config.as_bool` before reaching `TrainerConfig` — `bool("false")` would otherwise be `True` and silently flip the intended setting. The same module exposes `core.config.load_config(path)` for `includes:`-aware composition.
- Per-box training overrides live in `.env` (auto-loaded by `_bootstrap`): `HD_MAP_DEVICE`, `HD_MAP_MIXED_PRECISION`, `HD_MAP_LOG_DIR` (TensorBoard event-file root), `HD_MAP_CHECKPOINT_DIR`, plus the dataset / output paths. See [.env.example](../.env.example) for the full list.
- Training scripts (`train_ground.py`, `train_aerial.py`) auto-derive the dataset's `enable_bev` / `enable_voxelization` / `enable_point_cloud` flags from the branch's `Branch.requires` list (via `training.trainer_base.dataset_flags_from_requires`) and overwrite the YAML before instantiating the dataset. A YAML that left the flag unset still works for a branch that requires the corresponding field. See [branches/README.md](../src/branches/README.md#branchrequires--declared-data-dependencies).
- Outputs land under `outputs/<run_id>/` by convention; checkpoints under the categorized `<ckpt_dir>/<category>/<name>.{pt,best.pt,json}` layout (PR-4 — see [training/README.md#checkpoint-conventions](../src/training/README.md#checkpoint-conventions)); TensorBoard event files under `<HD_MAP_LOG_DIR>/<YYYYMMDD-HHMMSS>/` (one timestamped subdirectory per training-script invocation).
