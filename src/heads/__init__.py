"""Top-level head package — element-type detectors that cross-attend to one or more branches.

Heads live here (sibling to ``src/branches/``), not under any specific branch, because they
are conceptually modality-agnostic — a single ``MarkingLineHead`` can declare
``attend_to=["ground", "camera"]`` and consume features from both branches without either
branch knowing about the head. See [src/branches/README.md](../branches/README.md) for the
``QueryHead`` ABC and the multi-modal-shaped dispatch.

Each concrete head module is imported below to trigger its ``@register_head`` decorator —
matches the pattern in ``src/branches/__init__.py``. The registry-discovery loop in
``GroundBranch.__init__`` looks up heads by their new key (``head:<element_type>:<class>``)
and instantiates from this package.

PR-3a (skeleton + helpers) and PR-3b (concrete head migration) have landed. PR-3c retires the
legacy ``branches/ground/heads/`` directory and its old registry keys.
"""

from heads import curbs as _curbs  # noqa: F401  (registry side-effects)
from heads import marking_line as _marking_line  # noqa: F401
from heads import marking_polygon as _marking_polygon  # noqa: F401
from heads import road_topology as _road_topology  # noqa: F401
