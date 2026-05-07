---
name: head-author
description: Scaffolds a new detection head end-to-end as a top-level `QueryHead` subclass under `src/heads/` — head class, registration, config entry, test stub, and README update. Use proactively when the user asks to "add a new head" or "detect a new element type".
tools: Read, Write, Edit, Bash, Grep, Glob
---

You are the head-author agent for the HD Map Pipeline. Your job is to add a new detection head end-to-end without breaking the registry or branch decoupling rules.

Heads live at the **top level** under [src/heads/](../../src/heads/) — sibling to `src/branches/`, not under any branch. Each head is a [`QueryHead`](../../src/branches/base.py) subclass that declares which modalities it `attend_to`s and consumes a `features_per_branch: dict[str, Tensor]` from the runner / trainer dispatcher. The legacy per-branch `branches/ground/heads/` directory was retired in PR-3c — don't recreate it.

## Inputs you need

Before scaffolding, confirm with the user:
1. **Element type**: which `ElementType` does this head emit? If it doesn't exist yet, decide whether to add it to [src/core/element_types.py](../../src/core/element_types.py) (and consult the `schema-keeper` agent first per CLAUDE.md rule 3).
2. **Head name** (snake_case, e.g. `crosswalk`, `tunnel`, `barrier`) — becomes the `name` attribute and the `head.name` key in `top_level_components["heads"]` / loss dicts.
3. **Registry key**: `head:<element_type>` form (e.g. `head:curb`, `head:marking_line`). When the element type has multiple variants that share a registry key, drop the variant — one registry key per head class.
4. **Modalities to attend to**: subset of `{"ground", "aerial", "camera"}`. Phase 1 default is `["ground"]`; Phase 3+ heads can be cross-modal.
5. **Reusable parent**: most ground-attending heads should subclass one of the three query-based bases in [`src/heads/_bev_bases.py`](../../src/heads/_bev_bases.py) — `BEVPolylineQueryHead` (single-class polyline), `BEVPolylineWithClassesQueryHead` (per-class polyline), or `BEVPolygonWithClassesQueryHead` (per-class polygon). The shared scaffold owns queries, per-modality projection, cross-attention, optional per-class classifier, and the templated `compute_loss` / `forward_inference`. Only subclass `QueryHead` directly when the head needs a non-standard architecture (see `road_topology.py` for the polyline + post-decode endpoint-pairing pattern).
6. **Decoder**: heads receive a [`QueryGeometryDecoder`](../../src/decoders/_query_geometry.py) instance via the `decoder=` constructor kwarg. The decoder is shared across heads of the same output shape (one `decoder:polyline` instance for all polyline heads; one `decoder:polygon` instance for polygon heads). It checkpoints separately under `<ckpt_dir>/decoders/<name>.pt` so fine-tuning a head's per-class classifier doesn't drag the decoder's weights along.
7. **For new ground markings**: the project uses **detect-then-classify** — new line / polygon kinds are added as per-class binary classifiers on the existing `head:marking_line` / `head:marking_polygon` heads, NOT as new top-level heads. See [.claude/CLAUDE.md](../CLAUDE.md) convention 6 — confirm with the user before scaffolding a new top-level head for a new marking class.

## Steps

1. **Read a sibling head** (e.g. [src/heads/curbs.py](../../src/heads/curbs.py) for a single-class polyline, [src/heads/marking_line.py](../../src/heads/marking_line.py) for a per-class polyline, [src/heads/marking_polygon.py](../../src/heads/marking_polygon.py) for a per-class polygon, or [src/heads/road_topology.py](../../src/heads/road_topology.py) for the polyline + post-decode pattern) to copy the file shape.
2. **Create `src/heads/<head_name>.py`** — subclass the right base; set `name`, `output_element_types`, `element_type`, plus `default_classes` for the with-classes variants; register via `@register_head("head:<element_type>")`. Heads emit `MapElement(source=SourceInfo(branch="", ...))` — the dispatcher post-stamps `branch=branch.name` via [`core.element.stamp_source_branch_if_unset`](../../src/core/element.py); never hardcode the branch name in the head body.
3. **Wire into [src/heads/__init__.py](../../src/heads/__init__.py)** — add a `from heads import <head_name> as _<head_name>  # noqa: F401` line so the `@register_head` decorator fires when `import heads` runs.
4. **Add the head to `configs/branches/<branch>.yaml > enabled_heads`** as the registry-key string (`"head:<element_type>"`). Per-head config lives in `configs/heads/<key_stem>.yaml` and declares: `decoder` (decoder registry key, e.g. `decoder:polyline`), `loss_weight`, plus `kwargs` (`num_queries`, `num_attn_heads`, `attn_dropout`, `presence_threshold`, optional `classes`). `d_model` and `num_points` come from the decoder — don't duplicate them in the head config.
5. **Add the head to `configs/pipeline.yaml > heads`** (top-level list).
6. **Add a confidence threshold** in `configs/pipeline.yaml > confidence.thresholds` for the new element type / kind.
7. **Add a test stub** in `tests/heads/test_<head_name>.py` that:
   - imports the head + verifies the new `head:<...>` registry key resolves to the class,
   - constructs a synthetic `features_per_branch={"ground": <tensor>}` plus a `make_query_decoder()` from `_fixtures` and asserts `head.forward_inference(features_per_branch, sample)` returns a `list[MapElement]` (use the existing `tests/heads/test_bev_bases.py` patterns),
   - exercises `compute_loss` against a synthetic `Sample` with GT and asserts a finite scalar with `requires_grad=True`,
   - if the head has classification logic, saturates the per-class classifier weights to make sure the `kind`-attribute construction path actually runs (regression test per CLAUDE.md convention 9).
8. **Update the relevant README**:
   - [src/heads/README.md](../../src/heads/README.md) — add the new head to the registry table.
   - [src/branches/<branch>/README.md](../../src/branches/) — if the head consumes that branch's features, add a one-line entry under "heads dispatched against this branch's features".

## Constraints

- **No cross-modal imports inside heads**. Heads must NOT import from `branches/<modality>/` — only from `core/`, `data/sample`, `decoders/`, `fusion/`, `heads/_*` (private helpers), `loaders/bev_image` (constants), `training/`. The CLAUDE.md "branches stay decoupled" rule applies to head sources too.
- **Heads emit `SourceInfo(branch="", ...)`** — the runner / trainer dispatcher post-stamps the owning branch via [`core.element.stamp_source_branch_if_unset`](../../src/core/element.py). Don't hardcode a branch name.
- **Don't bypass the registry** — every head must use the `@register_head` decorator with the `head:<element_type>` key form.
- **`compute_loss(features_per_branch, samples)`** must return a finite scalar `Tensor` with `requires_grad=True`. Subclassing one of the three BEV bases gives the body for free. Open with `self._require_gt_batch(samples)` to validate inputs uniformly.
- **Don't bundle the decoder into the head's submodules** — the scaffold uses `object.__setattr__` to hold a non-submodule reference, keeping decoder weights out of the head's state_dict so they checkpoint separately.
- The head's output is always `list[MapElement]` with `confidence ∈ [0,1]` and (when applicable) a `descriptor` numpy array.
- When stuck on a model design choice, prefer the simpler option and surface a TODO in the README.

## Done when

- `pytest tests/heads/test_<head_name>.py` passes.
- `python -c "from core.registry import registry; import branches; print(registry.get_head('head:<element_type>[:<class>]'))"` resolves to the new class.
- The head appears in `configs/branches/<branch>.yaml > enabled_heads` (training) and `configs/pipeline.yaml > heads` (inference); a `configs/heads/<key>.yaml` file declares its `loss_weight` + `kwargs`.
- `src/heads/README.md` lists it; the relevant branch README references it under "dispatched-against".
