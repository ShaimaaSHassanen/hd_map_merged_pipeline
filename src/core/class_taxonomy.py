"""Per-class taxonomy + element-construction helpers shared by the unified-seg head and
the offline aggregator.

Single source of truth for the per-class metadata that the segmentation pipeline emits:
- :data:`CLASS_TO_KIND` — class name → ``"polyline"`` or ``"polygon"`` (drives which
  post-processing primitive runs on the class's mask).
- :data:`CLASS_TO_ELEMENT_TYPE` — class name → :class:`ElementType` for the emitted
  ``MapElement``.
- :func:`make_seg_map_element` — single constructor used by both the per-sample head
  and the aggregator so the emitted shape (attributes, source-info convention) stays
  consistent.

Names match the **3DHD canonical taxonomy** (:mod:`loaders.taxonomies.three_dhd`); the
loader's ``cls`` field passes through to ``MapElement.attributes["kind"]`` which the
metric / extractor lookup against these dicts. The original curb-naming bug
(``high_curb`` vs ``curb_high``) is fixed by keeping this file as the only place the
class names are defined.
"""
from __future__ import annotations

import numpy as np

from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D


# Per-class output shape — drives which post-processing primitive runs on each class's
# accumulated mask (skeletonize for polyline kinds, contour-find for polygon kinds).
CLASS_TO_KIND: dict[str, str] = {
    # Curbs (polyline). Names match the 3DHD taxonomy — the loader passes ``cls`` from
    # ``Curbs.json`` (``high_curb``/``low_curb``) straight through to
    # ``attributes.kind``, so this file's class names must match exactly or the
    # rasterization silently drops every GT curb and the metric buckets predictions
    # and GT under different keys.
    "high_curb": "polyline",
    "low_curb": "polyline",
    # Line markings (polyline)
    "solid": "polyline",
    "dashed": "polyline",
    "stop_line": "polyline",
    # Lane centerlines (polyline; topology relations derived in a later stage)
    "lane": "polyline",
    # Polygon markings
    "pedestrian_crossing": "polygon",
    "chevron": "polygon",
    "arrow_left": "polygon",
    "arrow_straight": "polygon",
    "arrow_right": "polygon",
    "arrow_straight_left": "polygon",
    "arrow_straight_right": "polygon",
    "arrow_deflection_left": "polygon",
    "arrow_deflection_right": "polygon",
    "arrow_left_right": "polygon",
    "bicycle_crossing": "polygon",
    # NOTE: 3DHD also emits `Markings_Polygon_Negation.json`, `_Symbol.json`, and
    # `_Text.json` (kinds `negation` / `symbol` / `text`). They're intentionally NOT
    # listed here yet because adding a class changes the unified-seg head's final
    # classifier dim from 17 → 20, which breaks state_dict loading on existing 17-
    # class checkpoints. Re-add them once the head is retrained from scratch.
}


# Per-class :class:`ElementType` for the emitted ``MapElement``.
CLASS_TO_ELEMENT_TYPE: dict[str, ElementType] = {
    "high_curb": ElementType.CURB,
    "low_curb": ElementType.CURB,
    "solid": ElementType.MARKING_LINE,
    "dashed": ElementType.MARKING_LINE,
    "stop_line": ElementType.MARKING_LINE,
    "lane": ElementType.LANE,
    "pedestrian_crossing": ElementType.MARKING_POLYGON,
    "chevron": ElementType.MARKING_POLYGON,
    "arrow_left": ElementType.MARKING_POLYGON,
    "arrow_straight": ElementType.MARKING_POLYGON,
    "arrow_right": ElementType.MARKING_POLYGON,
    "arrow_straight_left": ElementType.MARKING_POLYGON,
    "arrow_straight_right": ElementType.MARKING_POLYGON,
    "arrow_deflection_left": ElementType.MARKING_POLYGON,
    "arrow_deflection_right": ElementType.MARKING_POLYGON,
    "arrow_left_right": ElementType.MARKING_POLYGON,
    "bicycle_crossing": ElementType.MARKING_POLYGON,
}


def make_seg_map_element(
    cls: str,
    geometry_pts: np.ndarray,
    confidence: float,
    *,
    source_head: str,
    sample_id: str = "",
    extra_attrs: dict | None = None,
) -> MapElement:
    """Build a ``MapElement`` for a per-class segmentation output.

    ``cls`` looks up ``element_type`` and the ``"polyline" / "polygon"`` shape via
    :data:`CLASS_TO_ELEMENT_TYPE` and :data:`CLASS_TO_KIND`. ``geometry_pts`` is
    ``(N, 3)`` UTM xyz; the function picks ``Polyline3D`` or ``Polygon3D`` from the
    class kind. ``source_head`` is the originating identifier (e.g.
    ``"bev_unified_seg"`` for per-sample, ``"aggregated_<class>"`` for aggregated);
    ``extra_attrs`` adds free-form attributes alongside the canonical ``"kind"`` key.
    """
    kind = CLASS_TO_KIND[cls]
    element_type = CLASS_TO_ELEMENT_TYPE[cls]
    geometry_cls = Polyline3D if kind == "polyline" else Polygon3D
    attrs = {"kind": cls}
    if extra_attrs:
        attrs.update(extra_attrs)
    return MapElement(
        element_type=element_type,
        geometry=geometry_cls(points=geometry_pts),
        attributes=attrs,
        confidence=float(np.clip(confidence, 0.0, 1.0)),
        source=SourceInfo(branch="", head=source_head, sample_id=sample_id),
    )


__all__ = [
    "CLASS_TO_ELEMENT_TYPE",
    "CLASS_TO_KIND",
    "make_seg_map_element",
]
