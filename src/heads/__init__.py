"""Top-level head package — element-type detectors that cross-attend to one or more branches.

Heads live here (sibling to ``src/branches/``), not under any specific branch, because they
are conceptually modality-agnostic — a single ``MarkingLineHead`` can declare
``attend_to=["ground", "camera"]`` and consume features from both branches without either
branch knowing about the head. See [src/branches/README.md](../branches/README.md) for the
``QueryHead`` ABC and the multi-modal-shaped dispatch.

PR-3a (this commit) introduces only the package skeleton + shared helpers:
- ``_classifier.py`` — the ``PerClassClassifier`` no-softmax-coupling per-class binary
  classifier (moved from ``branches/ground/heads/_classifier.py``).
- ``_bev_utils.py`` — BEV pixel → UTM back-projection + ``elements_from_mask`` MVP polyline
  decoder (extracted from ``branches/ground/heads/base.py``).

PR-3b will migrate the five concrete heads (``curbs``, ``marking_line_*``,
``marking_polygon_*``, ``road_topology``) here. PR-3c removes the legacy ``branches/ground/heads/``
directory and the supporting ``Branch.heads`` machinery.

No imports happen at package init time during PR-3a — there are no concrete heads to register
yet. Once heads land in PR-3b, this ``__init__`` will import them to trigger registry
side-effects (matching the pattern in ``src/branches/__init__.py``).
"""
# TODO(PR-3b): import concrete heads here so their @register_head decorators fire on package
# import (mirror src/branches/__init__.py). Without this, registry-driven discovery silently
# breaks for the new heads.
