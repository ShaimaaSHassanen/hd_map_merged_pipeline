"""Top-level head package — element-type detectors that cross-attend to one or more branches.

Heads live here (sibling to ``src/branches/``), not under any specific branch, because they
are conceptually modality-agnostic. A multi-modal head declares ``attend_to=["ground",
"camera"]`` and consumes features from both branches without either branch knowing about
the head. The ``QueryHead`` abstract base class lives in [src/branches/base.py](../branches/base.py).

Each concrete head module is imported below to trigger its ``@register_head`` decorator.
The runner / trainer discover heads by registry key (``head:<element_type>[:<variant>]``)
and instantiate via ``registry.get_head(key)``.
"""

from heads import curbs as _curbs  # noqa: F401  (registry side-effects)
from heads import marking_line as _marking_line  # noqa: F401
from heads import marking_polygon as _marking_polygon  # noqa: F401
from heads import road_topology as _road_topology  # noqa: F401
from heads import unified_seg as _unified_seg  # noqa: F401  (segmentation fallback head)
