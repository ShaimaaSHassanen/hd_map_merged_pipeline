# `configs/` — composed YAML config layout

Per-component YAML files composed by train scripts and the inference runner via `core.config.load_config(path)`, which resolves `includes:` blocks recursively via `OmegaConf.merge`.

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
│   ├── marking_line.yaml
│   ├── marking_polygon.yaml
│   └── road_topology.yaml
├── decoders/
│   ├── polyline.yaml                  # `decoder:polyline` — shared by polyline-shaped heads
│   └── polygon.yaml                   # `decoder:polygon` — shared by polygon-shaped heads
└── datasets/
    ├── 3dhd.yaml                      # 3DHD CityScenes (training/dev)
    └── production.yaml                # raw production capture (no GT)
```

Cross-attention blocks live inside each head module (`self.attn`); the geometry decoder is a separate top-level trainable component, shared across heads of the same output shape (one `PolylineDecoder` instance for curbs / marking_line / road_topology; one `PolygonDecoder` instance for marking_polygon). Head configs reference their decoder by registry key under a top-level `decoder:` field; `d_model` and `num_points` live on the decoder config as the single source of truth.

## How train scripts compose

`scripts/train.py` and `scripts/pretrain_*.py` go through `training.setup.build_trainer`, which does roughly:

```python
training = load_config("configs/training.yaml")
branch   = load_config(args.branch_config)               # configs/branches/<name>.yaml
dataset  = load_config("configs/datasets/3dhd.yaml")["dataset"]
# Per-head configs resolved on the side, keyed by registry key:
for key in branch["enabled_heads"]:
    head_cfg = load_config(head_config_path(key))         # configs/heads/<key>.yaml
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
| `branches/<name>.yaml` | Branch architecture (`backbone_variant`, `bev_crop_size_px`, …) and `enabled_heads:` (list of `head:<element_type>` registry keys) |
| `heads/<head>.yaml` | Per-head top-level `decoder:` (registry key of the shared geometry decoder) + `loss_weight` + constructor `kwargs` (`num_queries`, `num_attn_heads`, `attn_dropout`, `presence_threshold`, optional `classes`). `d_model` and `num_points` come from the decoder, not the head. Filename matches the registry key with `:` replaced by `_` |
| `decoders/<kind>.yaml` | Per-decoder constructor `kwargs` (`d_model`, `num_points`, `hidden`). One instance per registry key per run; heads name it under `decoder:` |
| `datasets/<name>.yaml` | Intrinsic dataset properties (root path, CRS, `.bin` scaling, VRF crop, voxel size, tile cache). Wrapped under a top-level `dataset:` key so `pipeline.yaml`'s `includes:` merges them into a nested block. `split` is supplied at runtime; `enable_*` flags are auto-derived from `Branch.requires` (don't set them here) |
| `pipeline.yaml` | Inference runner. Uses `includes: [datasets/3dhd.yaml]`; declares branches, heads, exporters, confidence thresholds, fusion knobs |

## Adding a new component

| New thing | Where | Notes |
|---|---|---|
| New head | `heads/<key>.yaml` (with a `decoder:` field naming an existing decoder) + add the registry key under `branches/<branch>.yaml > enabled_heads` and `pipeline.yaml > heads:` | See [src/heads/README.md](../src/heads/README.md) and the `head-author` agent |
| New decoder | `decoders/<kind>.yaml` + register the class in `src/decoders/` via `@register_decoder("decoder:<kind>")` | See [src/decoders/README.md](../src/decoders/README.md) |
| New dataset | `datasets/<name>.yaml` | See [src/data/README.md](../src/data/README.md#plugging-in-your-own-data) |
| New branch | `branches/<name>.yaml` + register a trainer class for it in `src/training/setup.py::_BRANCH_TO_TRAINER_CLASS` | See [src/branches/README.md](../src/branches/README.md) |
| New exporter | No config needed unless the exporter exposes knobs; see [src/export/README.md](../src/export/README.md) | — |

## Conventions

- `${oc.env:VAR,default}` resolves env vars at load time. Strings only — round-trip through `core.config.as_bool` for any boolean config (`bool("false") == True` is the footgun).
- Don't deep-merge per-head configs into `training.yaml` — keep them one-file-per-head so a head can be disabled by removing it from `enabled_heads` without touching anything else.
- The dataset YAMLs wrap their content under a `dataset:` key so they can be `includes:`-merged into `pipeline.yaml` without colliding with top-level keys; consumers always dereference `cfg["dataset"]`.
