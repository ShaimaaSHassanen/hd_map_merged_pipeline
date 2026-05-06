# `heads/` — top-level cross-modal head package

Heads live here (sibling to [src/branches/](../branches/README.md)), not under any specific branch, because they are conceptually modality-agnostic: a `MarkingLineHead` can declare `attend_to=["ground", "camera"]` and consume features from both branches without either branch knowing about the head. See [src/branches/README.md](../branches/README.md) for the `QueryHead` ABC and the multi-modal-shaped dispatch contract (`features_per_branch: dict[str, Tensor]`).

This package's location (sibling to `branches/`, not nested under it) is dictated by [.claude/CLAUDE.md](../../.claude/CLAUDE.md) rule 5: heads must not import across branches. A `branches/heads/` location would either re-introduce that coupling or require ad-hoc `sys.path` gymnastics.

## Staging plan

This package is rolled in across three PRs of the Phase 1 head-architecture refactor:

| PR | Status | What lands |
|---|---|---|
| **PR-3a** | landed | Package skeleton + shared modality helpers. `_classifier.py` (`PerClassClassifier`) and `_bev_utils.py` (`bev_pixel_to_utm`, `elements_from_mask`) move from `branches/ground/heads/` here; the legacy files become thin re-export shims. `QueryHead` ABC lands in [branches/base.py](../branches/base.py) alongside the unchanged legacy `Head` / `DetectorHead` / `ClassifierHead`. No concrete heads register here yet. |
| **PR-3b** | landed | All five ground-attending heads migrated to `QueryHead` subclasses living in this package, registered under the new `head:<element_type>:<class>` keys. `Branch.modality` lands so heads receive `features_per_branch: dict[str, Tensor]` keyed by modality alias. The legacy `branches/ground/heads/` files stay alive (back-compat); `GroundBranch.__init__` uses a translation table from the legacy `enabled_heads` config names to the new registry keys. |
| **PR-3c** | not started | Delete `branches/ground/heads/` (including the re-export shims) and the legacy `Head` / `DetectorHead` / `ClassifierHead` ABCs. Drop the `_LEGACY_HEAD_NAME_TO_NEW_KEY` translation table from `GroundBranch` once `configs/branches/ground.yaml` migrates to the new keys. |

## What's wired today (PR-3b)

### Shared helpers

- [_classifier.py](_classifier.py) — `PerClassClassifier`. Independent-weights binary classifier per class; no softmax coupling. Used today via the `branches/ground/heads/_classifier.py` re-export shim AND directly by the new BEV bases below.
- [_bev_utils.py](_bev_utils.py) — `bev_pixel_to_utm(pixel, pose, image_size=BEV_SIZE_PX)` and `elements_from_mask(prob_mask, sample, element_type, source, ...)`. The MVP polyline-from-mask decoder.
- [_bev_bases.py](_bev_bases.py) — `BEVBinaryDetectorQueryHead` + `BEVPerClassClassifierQueryHead`. Reusable `QueryHead`-derived parents porting the legacy `BinaryDetectorHead` / `PerClassClassifierHead` patterns to the dict signature. They pull `features_per_branch["ground"]` at the top of `forward_inference` and still expose a `forward(features) -> raw_logits` for back-compat with `GroundBranch.forward_batch` / `compute_loss_batch` (PR-4 retires that path). `compute_loss(features_per_branch, sample)` raises `NotImplementedError` until PR-4 lifts loss into per-head dispatch.

### Concrete heads

| File | Class(es) | Registry key | `output_element_types` | `attend_to` |
|---|---|---|---|---|
| [curbs.py](curbs.py) | `CurbsHead` | `head:curb` | `CURB` | `["ground"]` |
| [marking_line.py](marking_line.py) | `MarkingLineDetectorHead` | `head:marking_line:detector` | `MARKING_LINE` | `["ground"]` |
| [marking_line.py](marking_line.py) | `MarkingLineClassifierHead` | `head:marking_line:classifier` | `MARKING_LINE` (with `attributes.kind`) | `["ground"]` |
| [marking_polygon.py](marking_polygon.py) | `MarkingPolygonDetectorHead` | `head:marking_polygon:detector` | `MARKING_POLYGON` | `["ground"]` |
| [marking_polygon.py](marking_polygon.py) | `MarkingPolygonClassifierHead` | `head:marking_polygon:classifier` | `MARKING_POLYGON` (with `attributes.kind`) | `["ground"]` |
| [road_topology.py](road_topology.py) | `RoadTopologyHead` | `head:road_topology` | `LANE`, `RELATION` | `["ground"]` |

Every concrete head's `forward_inference` pulls the `"ground"` modality from `features_per_branch` at the top and proceeds with the existing BEV → mask → polyline / polygon / topology logic. `attend_to` lists stay `["ground"]` until Phase 4 plugs in aerial + camera and flips them.

The package `__init__.py` imports all five concrete head modules to trigger their `@register_head` side-effects; `src/branches/__init__.py` imports `heads` so the registry is populated whenever the runtime touches branches.
