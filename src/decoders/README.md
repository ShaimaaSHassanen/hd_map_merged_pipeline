# `decoders/` — top-level geometry decoders

Per-shape geometry decoders: small trainable modules that map a fused query token to a structured geometric output (polyline / polygon / future point+attrs / future lane-graph). Decoders live here at the top level — sibling to [`src/branches/`](../branches/README.md) and [`src/heads/`](../heads/README.md) — because they're shared across heads of the same output shape and check-point independently of any single head.

## Why decoders are top-level (not nested under heads)

A polyline-shaped decoder serves every polyline-shaped head (curbs, marking lines, lane centerlines). Bundling it under one head would either force every other head to import that head (re-coupling unrelated heads), or duplicate the decoder across heads (preventing the model from learning generic polyline-decoding from all polyline-shaped supervision at once). Top-level placement keeps:

- **One decoder instance per output shape per run.** [`src/training/setup.py::build_heads_with_shared_decoders`](../training/setup.py) instantiates each decoder once and passes it to every head that names it under `decoder:` in `configs/heads/<key>.yaml`.
- **Independent checkpoints.** Decoders save to `<ckpt_dir>/decoders/<short_name>.pt` (see [training/README.md#checkpoint-conventions](../training/README.md)); per-class classifier weights save under `<ckpt_dir>/heads/...`. Fine-tuning a single class touches only that class's `nn.Linear` — never the shared decoder.
- **No leakage into head state_dicts.** Heads hold the decoder via `object.__setattr__(self, "_decoder", decoder)` so it's not registered as a submodule. See [`heads/_bev_bases.py`](../heads/_bev_bases.py).

## Modules

| File | Class | Registry key | Output shape |
|---|---|---|---|
| [_query_geometry.py](_query_geometry.py) | `QueryGeometryDecoder` | — (base class, not registered) | `(batch, num_queries, num_points, 3)` + presence logit |
| [polyline.py](polyline.py) | `PolylineDecoder` | `decoder:polyline` | Polyline control points |
| [polygon.py](polygon.py) | `PolygonDecoder` | `decoder:polygon` | Polygon perimeter vertices |

`PolylineDecoder` and `PolygonDecoder` are thin subclasses of the shared `QueryGeometryDecoder` kernel — the architecture (per-query MLP trunk + linear presence head + linear geometry head) is identical; the registry key and the semantic label of `num_points` (control points vs vertices) are the only differences. Heads consume the decoder's output dict (`presence`, `geometry`) and back-project the geometry from vehicle reference frame to UTM via [`core.vrf.vrf_to_utm`](../core/vrf.py) before emitting [`MapElement`](../core/element.py).

## Registry

Decoders register through `@register_decoder("decoder:<kind>")` from [`core.registry`](../core/registry.py). Resolve a decoder class with `registry.get_decoder("decoder:polyline")`. The `decoder:` registry-key form is parallel to `head:<element_type>` and `branch:<name>` — keep that convention when adding new decoders.

## Per-decoder config

Each `configs/decoders/<kind>.yaml` declares the decoder's constructor `kwargs`:

| Key | Meaning |
|---|---|
| `kwargs.d_model` | Token dimension feeding the decoder. Must match every consuming head's `d_model` (the head reads `d_model` from the decoder — single source of truth). |
| `kwargs.num_points` | Polyline control-point count (polyline decoder) / polygon vertex count (polygon decoder). |
| `kwargs.hidden` | MLP trunk width. Defaults to `d_model` when omitted. |

Heads reference the decoder by registry key under their own config's top-level `decoder:` field (e.g. `decoder: decoder:polyline` in `configs/heads/curb.yaml`); they do **not** redeclare `d_model` or `num_points`.

## Future decoders

| Phase | Decoder | Output shape | Consumers |
|---|---|---|---|
| 4 | `PointAttrsDecoder` (`decoder:point_attrs`) | Point + size + yaw | Sign, traffic-light, pole heads |
| 4+ | `LaneGraphDecoder` (`decoder:lane_graph`) | Edge list with relation type | Road-topology head (replaces today's post-decode endpoint pairing) |

Both are placeholders today — the registry key is reserved; the `configs/decoders/` stubs land alongside the heads that consume them.
