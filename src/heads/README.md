# `heads/` — top-level cross-modal head package

Heads live here (sibling to [src/branches/](../branches/README.md) and [src/decoders/](../decoders/)), not under any specific branch, because they are conceptually modality-agnostic: a `MarkingLineHead` can declare `attend_to=["ground", "camera"]` and consume features from both branches without either branch knowing about the head. See [src/branches/README.md](../branches/README.md) for the `QueryHead` ABC and the multi-modal-shaped dispatch contract (`features_per_branch: dict[str, Tensor]`).

This package's location (sibling to `branches/`, not nested under it) is dictated by [.claude/CLAUDE.md](../../.claude/CLAUDE.md) rule 5: heads must not import across branches. A `branches/heads/` location would either re-introduce that coupling or require ad-hoc `sys.path` gymnastics.

## Head shape

Every concrete head is a `QueryHead` subclass with three building blocks (see [_bev_bases.py](_bev_bases.py)):

1. **Learnable query bank** — `nn.Parameter` of shape `(num_queries, d_model)`. Each query is a detection slot that learns to specialize on a distinct instance of the head's element type during training.
2. **Cross-attention** ([fusion.CrossAttentionBlock](../fusion/cross_attention.py)) — queries attend to per-modality position-encoded backbone tokens listed in `attend_to`. Per-modality input projections (`nn.Linear` per modality in `attend_to`) map each backbone's channel count onto the head's shared `d_model`.
3. **Geometry decoder** ([decoders.QueryGeometryDecoder](../decoders/_query_geometry.py)) — supplied at head construction time, NOT owned by the head (held via `_decoder` non-submodule reference so its parameters check-point under `decoders/<name>.pt`, not under the head). Maps each fused query token to `{"presence": (B, N), "geometry": (B, N, num_points, 3)}`.
4. **Optional per-class classifier** ([_classifier.py](_classifier.py) `PerClassClassifier`) — head-local. With-classes variants own one `nn.Linear(d_model, 1)` per class; independent classifiers, no softmax coupling. Owned by the head (not the decoder) so the active-learning fine-tuning loop can update a single class's weights without touching the shared decoder.

**Loss path** — query predictions match GT elements via Hungarian assignment ([fusion.hungarian_match_batch](../fusion/hungarian.py)); matched queries are supervised with [training.losses_set.set_prediction_loss](../training/losses_set.py) (presence BCE + geometry L1 on matched pairs + per-class BCE on matched pairs). Unmatched queries learn presence=0.

**Inference path** — for each query whose `presence_logit > presence_threshold`, the decoder's vehicle-frame points are back-projected to UTM via [core.vrf.vrf_to_utm](../core/vrf.py) and emitted as a `MapElement(geometry=Polyline3D|Polygon3D, ...)`. With-classes heads pick the highest-probability class via `_argmax_class`.

## Shared helpers

- [_bev_bases.py](_bev_bases.py) — `_QueryHeadScaffold` template with shared `compute_loss` / `forward_inference`. Three concrete bases:
  - `BEVPolylineQueryHead` — single-class polyline (curb / road centerline).
  - `BEVPolylineWithClassesQueryHead` — per-class polyline (line markings: detect-then-classify in one head).
  - `BEVPolygonWithClassesQueryHead` — per-class polygon (polygon markings).
- [_classifier.py](_classifier.py) — `PerClassClassifier`. Independent-weights binary classifier per class; surfaced through `QueryHead.freeze_all_except_class`.
- [_constants.py](_constants.py) — `GROUND_MODALITY` etc. for `attend_to` lists.

## Concrete heads

| File | Class | Registry key | `output_element_types` | `attend_to` |
|---|---|---|---|---|
| [curbs.py](curbs.py) | `CurbsHead` | `head:curb` | `CURB` | `["ground"]` |
| [marking_line.py](marking_line.py) | `MarkingLineHead` | `head:marking_line` | `MARKING_LINE` (with `attributes.kind`) | `["ground"]` |
| [marking_polygon.py](marking_polygon.py) | `MarkingPolygonHead` | `head:marking_polygon` | `MARKING_POLYGON` (with `attributes.kind`) | `["ground"]` |
| [road_topology.py](road_topology.py) | `RoadTopologyHead` | `head:road_topology` | `LANE`, `RELATION` | `["ground"]` |

Every concrete head's `forward_inference` runs cross-attention via `_attend(features_per_branch)` then dispatches to the externally-supplied `QueryGeometryDecoder`. `RoadTopologyHead` adds a post-decode endpoint-pairing pass to emit `RELATION` edges. `attend_to` lists stay `["ground"]` until Phase 3 plugs in aerial + camera.

The package `__init__.py` imports all four concrete head modules to trigger their `@register_head` side-effects; `src/branches/__init__.py` imports `heads` so the registry is populated whenever the runtime touches branches.

## Per-head config schema

Each `configs/heads/<key>.yaml` declares:

| Key | Meaning |
|---|---|
| `decoder` | Registry key of the geometry decoder this head shares (`decoder:polyline` / `decoder:polygon`). The trainer instantiates each decoder once via [`build_heads_with_shared_decoders`](../training/setup.py) and passes it to every head that names it. The head reads `d_model` and `num_points` off the decoder — single source of truth, not duplicated in head kwargs. |
| `loss_weight` | Multiplier on the head's set-prediction loss inside the trainer's per-batch sum |
| `kwargs.in_channels` | Channel count of the modality features the head's projection layer receives |
| `kwargs.num_queries` | Detection-slot count (upper bound on instances per scene) |
| `kwargs.num_attn_heads` | Multi-head-attention head count inside `CrossAttentionBlock` |
| `kwargs.attn_dropout` | Cross-attention dropout |
| `kwargs.presence_threshold` | Inference-time cutoff on the query presence logit |
| `kwargs.classes` (optional) | Per-class binary classifier names for with-classes heads |

The decoder is held as a non-submodule reference (`object.__setattr__(self, "_decoder", decoder)` inside `_QueryHeadScaffold.__init__`) so the decoder's parameters do **not** appear in the head's `state_dict`. Decoder weights checkpoint independently under `<ckpt_dir>/decoders/<short_name>.pt`; per-class classifier weights checkpoint under `<ckpt_dir>/heads/<head_name>/<class>.pt` via `named_subcomponents`.
