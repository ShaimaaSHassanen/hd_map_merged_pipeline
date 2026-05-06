# `heads/` — top-level cross-modal head package

Heads live here (sibling to [src/branches/](../branches/README.md)), not under any specific branch, because they are conceptually modality-agnostic: a `MarkingLineHead` can declare `attend_to=["ground", "camera"]` and consume features from both branches without either branch knowing about the head. See [src/branches/README.md](../branches/README.md) for the `QueryHead` ABC and the multi-modal-shaped dispatch contract (`features_per_branch: dict[str, Tensor]`).

This package's location (sibling to `branches/`, not nested under it) is dictated by [.claude/CLAUDE.md](../../.claude/CLAUDE.md) rule 5: heads must not import across branches. A `branches/heads/` location would either re-introduce that coupling or require ad-hoc `sys.path` gymnastics.

## Staging plan

This package is rolled in across three PRs of the Phase 1 head-architecture refactor:

| PR | Status | What lands |
|---|---|---|
| **PR-3a** | landed | Package skeleton + shared modality helpers. `_classifier.py` (`PerClassClassifier`) and `_bev_utils.py` (`bev_pixel_to_utm`, `elements_from_mask`) move from `branches/ground/heads/` here; the legacy files become thin re-export shims. `QueryHead` ABC lands in [branches/base.py](../branches/base.py) alongside the unchanged legacy `Head` / `DetectorHead` / `ClassifierHead`. No concrete heads register here yet. |
| **PR-3b** | not started | Migrate the five concrete ground-attending heads (`curbs`, `marking_line_detector`, `marking_line_classifier`, `marking_polygon_detector`, `marking_polygon_classifier`, `road_topology`) to `QueryHead` subclasses living in this package. Each declares `attend_to=["ground"]`. |
| **PR-3c** | not started | Delete `branches/ground/heads/` (including the re-export shims) and the legacy `Head` / `DetectorHead` / `ClassifierHead` ABCs. Update the head registry to the new `head:<element_type>:<class>` key convention. |

## What's wired today (PR-3a)

- [_classifier.py](_classifier.py) — `PerClassClassifier`. Independent-weights binary classifier per class; no softmax coupling. Used today via the `branches/ground/heads/_classifier.py` re-export shim by the existing `PerClassClassifierHead` BEV concrete; consumed directly by PR-3b's migrated heads.
- [_bev_utils.py](_bev_utils.py) — `bev_pixel_to_utm(pixel, pose, image_size=BEV_SIZE_PX)` and `elements_from_mask(prob_mask, sample, element_type, source, ...)`. The MVP polyline-from-mask decoder. Lives here (not under `branches/ground/`) because PR-3b's `QueryHead`s — which can't import from any `branches/` sub-package — need them.
- The package `__init__.py` is intentionally empty: there are no concrete heads to register-on-import yet. PR-3b will add the registry-side-effect imports here.
