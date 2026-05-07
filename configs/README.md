# `configs/` — composed YAML config layout

PR-4 split the per-script monolithic YAMLs into one-component-per-file. Train scripts and the inference runner compose these via `core.config.load_config(path)` (which resolves `includes:` blocks recursively via `OmegaConf.merge`).

## Layout

```
configs/
├── training.yaml                      # shared trainer defaults + augmentation
├── pipeline.yaml                      # inference runner (uses `includes:`)
├── branches/
│   ├── ground.yaml                    # `ground_2_5d` arch + enabled_heads
│   └── aerial.yaml                    # `aerial_3d` arch + enabled_heads
├── heads/
│   ├── curb.yaml
│   ├── marking_line_detector.yaml
│   ├── marking_line_classifier.yaml
│   ├── marking_polygon_detector.yaml
│   ├── marking_polygon_classifier.yaml
│   └── road_topology.yaml
├── fusion/
│   └── cross_attention.yaml           # stub — fills with PR-6
├── decoders/
│   ├── polyline.yaml                  # stubs — fill with PR-7 / Phase 2
│   ├── polygon.yaml
│   ├── point_attrs.yaml
│   └── lane_graph.yaml
└── datasets/
    ├── 3dhd.yaml                      # 3DHD CityScenes (training/dev)
    └── production.yaml                # raw production capture (no GT)
```

## How train scripts compose

`scripts/train_ground.py` and `scripts/train_aerial.py` do roughly:

```python
training = load_config("configs/training.yaml")
branch   = load_config(args.branch_config)               # configs/branches/<name>.yaml
dataset  = load_config("configs/datasets/3dhd.yaml")
# Per-head configs resolved on the side, keyed by registry key:
for key in branch["enabled_heads"]:
    head_cfg = load_config(_head_config_path(key))       # configs/heads/<key>.yaml
    # head_cfg supplies `loss_weight` + `kwargs`.

cfg = TrainerConfig.from_dict(
    training["trainer"],
    max_iters_override=args.max_iters,
    dry_run_override=args.dry_run,
    loss_weights={head.name: head_cfg["loss_weight"], ...},
)
```

Per-head configs are resolved on the side (not via `includes:`) because they're keyed by registry key — folding them into a top-level `OmegaConf.merge` would conflate the different heads' `kwargs` blocks.

## What each file owns

| File | Owns |
|---|---|
| `training.yaml` | `trainer:` defaults (batch size, LR, ckpt dir, save / val cadence, `max_iters`, `mixed_precision`, …) and the `augmentation:` block (per-modality augmenter chains) |
| `branches/<name>.yaml` | Branch architecture (`backbone_variant`, `bev_crop_size_px`, …) and `enabled_heads:` (list of `head:<element_type>:<class>` registry keys) |
| `heads/<head>.yaml` | Per-head `loss_weight` + constructor `kwargs`. Filename matches the registry key with `:` replaced by `_` (`head:marking_line:detector` → `marking_line_detector.yaml`) |
| `datasets/<name>.yaml` | Intrinsic dataset properties (root path, CRS, `.bin` scaling, VRF crop, voxel size, tile cache). `split` is supplied at runtime; `enable_*` flags are auto-derived from `Branch.requires` (don't set them here) |
| `fusion/<name>.yaml` | Per-fusion-module config. Stub today — `cross_attention.yaml` fills with PR-6 |
| `decoders/<kind>.yaml` | Per-decoder-kind config. Stubs today — fill with PR-7 / Phase 2 |
| `pipeline.yaml` | Inference runner. Uses `includes: [datasets/3dhd.yaml]`; declares branches, heads, exporters, confidence thresholds, fusion knobs |

## Adding a new component

| New thing | Where | Notes |
|---|---|---|
| New head | `heads/<key>.yaml` + add the registry key under `branches/<branch>.yaml > enabled_heads` and `pipeline.yaml > heads:` | See [src/branches/README.md](../src/branches/README.md#adding-a-new-head) |
| New dataset | `datasets/<name>.yaml` | See [src/data/README.md](../src/data/README.md#plugging-in-your-own-data) |
| New branch | `branches/<name>.yaml` + a new `scripts/train_<branch>.py` | See [src/branches/README.md](../src/branches/README.md) |
| New exporter | No config needed unless the exporter exposes knobs; see [src/export/README.md](../src/export/README.md) | — |

## Conventions

- `${oc.env:VAR,default}` resolves env vars at load time. Strings only — round-trip through `core.config.as_bool` for any boolean config (`bool("false") == True` is the footgun).
- Don't deep-merge per-head configs into `training.yaml` — keep them one-file-per-head so a head can be disabled by removing it from `enabled_heads` without touching anything else.
- Stub files (`fusion/cross_attention.yaml`, `decoders/*.yaml`) exist deliberately so config-keeper can detect when a component's params arrive without a config home. Don't delete them; fill them in when the component lands.
