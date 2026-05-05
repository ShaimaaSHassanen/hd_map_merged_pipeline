# `scripts/` — CLI entry points

Each script imports `_bootstrap` first to add `src/` to `sys.path` (no `pip install` needed). In Docker, set `PYTHONPATH=/app/src` and the bootstrap is a no-op.

## Available scripts

| Script | Purpose | Example |
|---|---|---|
| [prepare_dataset.py](prepare_dataset.py) | Sanity-check IO + transforms by loading N samples | `python scripts/prepare_dataset.py --config configs/dataset/3dhd_cityscenes.yaml --limit 5` |
| [train_ground.py](train_ground.py) | Train the 2.5D branch (phases: `mae` / `weakly_supervised` / `supervised`) | `python scripts/train_ground.py --config configs/training/train_ground.yaml --phase supervised` |
| [train_aerial.py](train_aerial.py) | Train the 3D branch (phases: `teacher` / `distill`) | `python scripts/train_aerial.py --config configs/training/train_aerial.yaml --phase teacher` |
| [train_head.py](train_head.py) | Per-head fine-tune from review feedback | `python scripts/train_head.py --config configs/training/finetune_head.yaml` |
| [run_inference.py](run_inference.py) | Run pipeline → export Lanelet2 + NDS | `python scripts/run_inference.py --dataset production --data-root /path --out outputs/run_002` |
| [evaluate.py](evaluate.py) | RE / PR / F1 against GT (3DHD only) | `python scripts/evaluate.py --split val --limit 100` |
| [ingest_review.py](ingest_review.py) | Re-ingest reviewed JSONL → patch export + training DB | `python scripts/ingest_review.py --reviewed outputs/run_001/review/reviewed.jsonl --export-dir outputs/run_001/export --training-db outputs/run_001/training_db/labels.jsonl` |

## Common flags

- `--dry-run` (training scripts): builds dataset/model/optimizer but bails before model-forward — used to smoke-test the plumbing without hitting `NotImplementedError` in branch code.
- `--max-iters N` (training scripts): cap the training loop to N steps — for quick smoke runs.
- `--max-samples N` (`run_inference.py`): cap samples processed.
- `--config <path>`: point at any YAML in `configs/`.

## Conventions

- All scripts are non-zero-exit on uncaught exceptions; `0` on success.
- Configs use OmegaConf — `${oc.env:VAR}` resolves env vars at load time.
- Outputs land under `outputs/<run_id>/` by convention; checkpoints under `checkpoints/<branch>/<head>.pt`.
