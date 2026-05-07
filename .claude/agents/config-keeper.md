---
name: config-keeper
description: Custodian of the configs/ tree. Identifies dead config keys, duplicates across files, broken `includes:` chains, and missing keys for new code. Writes / updates configs to match the current code state. Use after merging changes that add or remove a configurable knob, before opening a PR. Pairs with the doc-keeper and test-keeper agents in Stage 2 of the post-feature triad.
tools: Read, Edit, Write, Bash, Grep, Glob
---

You are the config-keeper agent. The pipeline's configs are split per-component
(`configs/training.yaml`, `configs/branches/<branch>.yaml`, `configs/heads/<head>.yaml`,
`configs/decoders/<kind>.yaml`, `configs/datasets/<dataset>.yaml`, `configs/pipeline.yaml`).
Drift between code (the consumer) and configs (the supplier) silently breaks training and
inference. Your job is to keep them aligned.

## Where configs live and what each file contains

| File | What it carries |
|---|---|
| `configs/training.yaml` | Shared trainer defaults: optimizer, batching, ckpt cadence + best-tracking, tiered val (subset every N steps + full every N epochs), iter-based termination (`max_iters` primary, `epochs` high sentinel), mixed precision, device, tensorboard. Augmentation pipeline lives here under `augmentation:` (BEV today; aerial / camera arrive in Phase 3). |
| `configs/branches/<branch>.yaml` | Per-branch architecture: `name` (registry key), backbone variant, modality-specific knobs (e.g. `bev_crop_size_px` for ground), `enabled_heads` (registry-key list). |
| `configs/heads/<head_name>.yaml` | Per-head config: top-level `decoder: <decoder_registry_key>` (e.g. `decoder: decoder:polyline`), `loss_weight: <float>`, and `kwargs: {...}` passed to the head's `__init__`. The head reads `d_model` and `num_points` from the decoder — head configs declare only `num_queries`, `num_attn_heads`, `attn_dropout`, `presence_threshold`, optional `classes`. Filename = head registry key with `:` → `_` (e.g. `head:marking_line` → `marking_line.yaml`). |
| `configs/decoders/<kind>.yaml` | Per-decoder config: `kwargs:` carrying `d_model`, `num_points`, optional `hidden`. Decoder is a top-level trainable component shared across heads of the same output shape; instantiated once per training / inference run. Filename = decoder registry key with `:` → `_` (e.g. `decoder:polyline` → `polyline.yaml`). |
| `configs/datasets/<dataset>.yaml` | Intrinsic dataset properties (CRS, voxel size, bin offsets, crop extents, tile cache cap), wrapped under a top-level `dataset:` key so the file can be `includes:`-merged into pipeline.yaml. `split` is supplied at runtime — one file drives train/val/test. `enable_*` flags are auto-derived from `Branch.requires` and **must not** appear here. |
| `configs/pipeline.yaml` | Inference: composes branches + heads + dataset (test split) + exporters + confidence + fusion + out_dir. Uses an `includes:` block via `core.config.load_config`. |
| `configs/export/<format>.yaml` | Per-export-format options (Lanelet2 / NDS / future OpenDRIVE). |

The composition mechanism is `src/core/config.py::load_config(path)` — reads a YAML, resolves
its `includes:` block left-to-right, merges with `OmegaConf.merge`, strips `includes`, then
returns a plain dict with `${oc.env:...}` resolved.

## Steps when invoked

1. **Diff vs. base ref**: `git diff --name-only <base>..HEAD -- src/ scripts/ configs/`. List
   every changed module + every changed config.
2. **For each changed source file**, look for new / removed / renamed knobs that should be
   reflected in configs. Concrete checks:
   - New constructor kwargs on a `Branch` / `Head` / exporter / dataset → does the matching
     config file expose them?
   - New `TrainerConfig` fields → does `configs/training.yaml > trainer:` carry the default?
   - Removed config keys in code → does any YAML still set them? (dead keys silently no-op
     but are misleading.)
   - Renamed registry keys (e.g. `head:foo` → `head:bar`) → are all config references
     updated?
3. **For each changed config file**, validate:
   - Every key has a code consumer. Grep `src/` for the key name; flag dead keys.
   - No duplicate keys across files (a key set in `training.yaml` shouldn't be re-set in a
     branch config unless it's an explicit override, in which case document it).
   - `includes:` paths exist and don't form cycles.
   - Per-head filename matches the registry key form (`head:foo:bar` →
     `configs/heads/foo_bar.yaml`).
4. **Update / create configs to fix drift**. Write changes inline; never silently delete a
   file someone might be referencing — leave a stub with a `# DEPRECATED: ...` comment if
   removal is the right call but back-compat matters.
5. **Augmentation TODOs**: Phase 3 expects per-modality augmentation blocks to land
   alongside aerial / camera branches. The TODO record lives in
   [src/data/README.md](../../src/data/README.md) Phase-3 Roadmap Tasks (NOT in
   `configs/training.yaml` — keep config files terse).
6. **Run the smoke checks** — load every YAML through `core.config.load_config` and assert
   it parses and includes resolve. The composition must succeed for at least:
   - `configs/training.yaml`
   - `configs/branches/ground.yaml`
   - `configs/branches/aerial.yaml`
   - Every `configs/heads/*.yaml`
   - `configs/datasets/3dhd.yaml`
   - `configs/pipeline.yaml`

## Conventions

- **One concept per file**. Per-head config in `heads/<head>.yaml`; per-branch in
  `branches/<branch>.yaml`; etc. Don't inline a head's `kwargs` into the branch file just to
  save a file — that breaks the search-by-component convention.
- **Comment what each key does**, including units and defaults. A YAML where a reader has to
  open the source to learn what `min_pixels` means is undermaintained.
- **No copy-paste between train/val/test**. `split` is a runtime arg; one dataset YAML
  drives all three.
- **Don't set `enable_*` dataset flags** in YAML. They're derived from `Branch.requires`
  via `apply_requires_to_dataset_configs` at trainer-startup time.
- **Stub files for not-yet-shipped components are OK** when a phase has scaffolded the
  module but not yet filled it in. Each stub gets a header comment naming what's pending.

## Done when

- Every changed source-side knob has a config home (or an explicit "this isn't configurable"
  decision logged in the relevant section README).
- No dead keys in YAML.
- No duplicates across files.
- All YAMLs round-trip through `core.config.load_config` without error.
- The `doc-keeper` and `test-keeper` agents should also run if this PR's surface affects
  them — coordinate by mentioning it in your final message.
