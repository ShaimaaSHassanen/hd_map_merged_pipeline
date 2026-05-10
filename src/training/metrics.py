"""Per-element metrics for the ground branch's validation pass.

Two families of metrics — both Hungarian/greedy 1-to-1 matching against GT:

- ``per_class_pr_re_f1``: per-``kind`` precision / recall / F1 across ``MARKING_LINE``,
  ``MARKING_POLYGON``, and ``CURB`` predictions. Matching criteria follow 3DHDNet §V-A:
  ``MARKING_LINE`` and ``CURB`` use mean-vertex-distance under a per-kind threshold;
  ``MARKING_POLYGON`` uses 2D IoU of the planar projection.

- ``topology_edge_pr_re_f1``: matches predicted ``RELATION`` edges (each carries
  ``attributes.endpoints_utm = [(x, y), (x, y)]`` and ``attributes.relation_type``) to GT
  edges by endpoint-distance + ``relation_type`` equality. Reported separately so the weak
  Phase 0 topology baseline is legible against the per-class table.

Both functions return a flat dict keyed by ``"<group>/<kind>"`` (e.g.
``"f1/solid"``, ``"f1/successor"``) so they slot into ``BranchTrainer.validate()``'s
output unchanged.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

import numpy as np
from shapely.geometry import Polygon as ShapelyPolygon

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D, unique_vertex_count


@dataclass(frozen=True)
class MatchThresholds:
    """Per-kind matching thresholds for the per-class metric.

    - ``line_distance_m``: a predicted line matches a GT line when the mean min-distance from
      every predicted vertex to the GT polyline is below this value (and vice-versa, symmetric
      Hausdorff-style mean).
    - ``curb_distance_m``: same idea for curb polylines (separate knob since curbs tend to be
      longer and noisier than lane markings).
    - ``polygon_iou``: minimum 2D IoU for a polygon match.
    - ``edge_endpoint_m``: max sum-of-endpoint-distances for a topology edge match.
    """

    line_distance_m: float = 0.5
    curb_distance_m: float = 0.5
    polygon_iou: float = 0.3
    edge_endpoint_m: float = 2.0


DEFAULT_THRESHOLDS = MatchThresholds()


def per_class_pr_re_f1(
    predictions: Iterable[MapElement],
    gt_elements: Iterable[MapElement],
    thresholds: MatchThresholds = DEFAULT_THRESHOLDS,
) -> dict[str, float]:
    """Compute per-``kind`` precision / recall / F1 over a single sample's predictions.

    Predictions and GT are matched 1-to-1 within each ``kind`` bucket using greedy nearest-cost
    matching (cheap, deterministic, sufficient for sparse ground-element predictions). Returns
    a flat dict with keys ``"pr/<kind>"``, ``"re/<kind>"``, ``"f1/<kind>"`` for every kind that
    appeared in either side.

    A predicted element with no ``kind`` attribute (typical for the binary detectors that emit
    ``MARKING_LINE`` without a sub-class) is bucketed under the umbrella element type's value
    (``"marking_line"`` / ``"marking_polygon"`` / ``"curb"``) so the binary detector still gets
    measured.
    """
    pred_buckets = _bucket_by_kind(predictions)
    gt_buckets = _bucket_by_kind(gt_elements)
    out: dict[str, float] = {}
    for kind in sorted(set(pred_buckets) | set(gt_buckets)):
        preds = pred_buckets.get(kind, [])
        gts = gt_buckets.get(kind, [])
        tp = _greedy_match(preds, gts, thresholds)
        pr, re, f1 = _pr_re_f1(tp=tp, fp=len(preds) - tp, fn=len(gts) - tp)
        out[f"pr/{kind}"] = pr
        out[f"re/{kind}"] = re
        out[f"f1/{kind}"] = f1
    return out


def topology_edge_pr_re_f1(
    predictions: Iterable[MapElement],
    gt_elements: Iterable[MapElement],
    thresholds: MatchThresholds = DEFAULT_THRESHOLDS,
) -> dict[str, float]:
    """Compute per-``relation_type`` precision / recall / F1 for road-topology edges.

    Matches predicted ``RELATION`` elements (with ``attributes.endpoints_utm`` and
    ``attributes.relation_type``) to GT edges. Two edges match iff:

    - ``attributes.relation_type`` strings are equal, and
    - The sum of endpoint-to-endpoint distances (preferring the order that minimizes the sum)
      is below ``thresholds.edge_endpoint_m``.

    Edges without ``endpoints_utm`` (e.g. the GT entries from ``Relations.json`` that carry
    only ``id_from`` / ``id_to`` references) are skipped — only spatially-grounded edges
    contribute to the metric. Returns a flat dict keyed ``"pr/<relation_type>"`` etc.
    """
    pred_buckets = _bucket_relations_by_type(predictions)
    gt_buckets = _bucket_relations_by_type(gt_elements)
    out: dict[str, float] = {}
    for rel_type in sorted(set(pred_buckets) | set(gt_buckets)):
        preds = pred_buckets.get(rel_type, [])
        gts = gt_buckets.get(rel_type, [])
        tp = _greedy_edge_match(preds, gts, threshold_m=thresholds.edge_endpoint_m)
        pr, re, f1 = _pr_re_f1(tp=tp, fp=len(preds) - tp, fn=len(gts) - tp)
        out[f"pr/{rel_type}"] = pr
        out[f"re/{rel_type}"] = re
        out[f"f1/{rel_type}"] = f1
    return out


def _bucket_by_kind(elements: Iterable[MapElement]) -> dict[str, list[MapElement]]:
    """Group elements by ``attributes.kind`` (falling back to the element type's value)."""
    buckets: dict[str, list[MapElement]] = defaultdict(list)
    for el in elements:
        if el.element_type not in (ElementType.MARKING_LINE, ElementType.MARKING_POLYGON, ElementType.CURB):
            continue
        kind = el.kind or el.element_type.value
        buckets[kind].append(el)
    return buckets


def _bucket_relations_by_type(elements: Iterable[MapElement]) -> dict[str, list[MapElement]]:
    """Group ``RELATION`` elements by ``attributes.relation_type``. Skip ones without endpoints."""
    buckets: dict[str, list[MapElement]] = defaultdict(list)
    for el in elements:
        if el.element_type is not ElementType.RELATION:
            continue
        attrs = el.attributes or {}
        rel_type = attrs.get("relation_type")
        endpoints = attrs.get("endpoints_utm")
        if rel_type is None or endpoints is None:
            continue
        buckets[str(rel_type)].append(el)
    return buckets


def _greedy_match(
    preds: list[MapElement],
    gts: list[MapElement],
    thresholds: MatchThresholds,
) -> int:
    """Greedy 1-to-1 matching by element-type-appropriate cost. Returns the true-positive count."""
    if not preds or not gts:
        return 0
    cost = np.full((len(preds), len(gts)), np.inf, dtype=np.float64)
    for i, p in enumerate(preds):
        for j, g in enumerate(gts):
            cost[i, j] = _pair_cost(p, g, thresholds)
    return _greedy_pair_count(cost)


def _greedy_edge_match(
    preds: list[MapElement],
    gts: list[MapElement],
    threshold_m: float,
) -> int:
    if not preds or not gts:
        return 0
    cost = np.full((len(preds), len(gts)), np.inf, dtype=np.float64)
    for i, p in enumerate(preds):
        p_endpoints = _edge_endpoints(p)
        if p_endpoints is None:
            continue
        for j, g in enumerate(gts):
            g_endpoints = _edge_endpoints(g)
            if g_endpoints is None:
                continue
            d = _endpoint_pair_distance(p_endpoints, g_endpoints)
            if d <= threshold_m:
                cost[i, j] = d
    return _greedy_pair_count(cost)


def _greedy_pair_count(cost: np.ndarray) -> int:
    """Greedy minimum-cost 1-to-1 matching. Returns the number of pairs strictly below ``inf``."""
    if not np.isfinite(cost).any():
        return 0
    used_pred = np.zeros(cost.shape[0], dtype=bool)
    used_gt = np.zeros(cost.shape[1], dtype=bool)
    flat_order = np.argsort(cost, axis=None)
    pairs = 0
    for idx in flat_order:
        i, j = divmod(int(idx), cost.shape[1])
        if not np.isfinite(cost[i, j]):
            break
        if used_pred[i] or used_gt[j]:
            continue
        used_pred[i] = True
        used_gt[j] = True
        pairs += 1
    return pairs


def _pair_cost(p: MapElement, g: MapElement, thresholds: MatchThresholds) -> float:
    """Cost between a single prediction and GT. ``inf`` if they cannot match."""
    if p.element_type is not g.element_type:
        return float("inf")
    if p.element_type is ElementType.MARKING_LINE:
        d = _line_mean_distance_m(p, g)
        return d if d <= thresholds.line_distance_m else float("inf")
    if p.element_type is ElementType.CURB:
        d = _line_mean_distance_m(p, g)
        return d if d <= thresholds.curb_distance_m else float("inf")
    if p.element_type is ElementType.MARKING_POLYGON:
        iou = _polygon_iou(p, g)
        return -iou if iou >= thresholds.polygon_iou else float("inf")
    return float("inf")


def _line_mean_distance_m(p: MapElement, g: MapElement) -> float:
    """Symmetric mean min-distance between two polylines (vertices only — cheap & sufficient).

    Returns the average of: (mean distance from every predicted vertex to the GT polyline) and
    (mean distance from every GT vertex to the predicted polyline). Roughly a discrete
    Hausdorff-mean. Falls back to ``inf`` for non-polyline geometries.
    """
    p_pts = _polyline_xy(p)
    g_pts = _polyline_xy(g)
    if p_pts is None or g_pts is None or p_pts.size == 0 or g_pts.size == 0:
        return float("inf")
    p_to_g = _mean_min_vertex_distance(p_pts, g_pts)
    g_to_p = _mean_min_vertex_distance(g_pts, p_pts)
    return float((p_to_g + g_to_p) / 2.0)


def _polyline_xy(el: MapElement) -> np.ndarray | None:
    geom = el.geometry
    if isinstance(geom, Polyline3D):
        return np.asarray(geom.points[:, :2], dtype=np.float64)
    return None


def _mean_min_vertex_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Mean over rows of ``a`` of min-distance to any row of ``b``. ``a``, ``b`` are ``(N, 2)``."""
    diffs = a[:, None, :] - b[None, :, :]
    dists = np.sqrt((diffs**2).sum(axis=2))
    return float(dists.min(axis=1).mean())


def _polygon_iou(p: MapElement, g: MapElement) -> float:
    """2D IoU of two polygon planar projections. ``0.0`` for non-polygon geometries.

    Returns ``0.0`` for polygons with fewer than 3 unique vertices — shapely's
    ``Polygon`` constructor raises on degenerate inputs (``A linearring requires at
    least 4 coordinates``). This is a defence-in-depth: head emitters should also
    filter degenerate polygons before construction.
    """
    p_xy = _polygon_xy(p)
    g_xy = _polygon_xy(g)
    if p_xy is None or g_xy is None:
        return 0.0
    if unique_vertex_count(p_xy, tol=1e-6) < 3 or unique_vertex_count(g_xy, tol=1e-6) < 3:
        return 0.0
    p_poly = ShapelyPolygon(p_xy)
    g_poly = ShapelyPolygon(g_xy)
    if not p_poly.is_valid:
        p_poly = p_poly.buffer(0)
    if not g_poly.is_valid:
        g_poly = g_poly.buffer(0)
    if p_poly.is_empty or g_poly.is_empty:
        return 0.0
    inter = p_poly.intersection(g_poly).area
    union = p_poly.union(g_poly).area
    return float(inter / union) if union > 0 else 0.0




def _polygon_xy(el: MapElement) -> np.ndarray | None:
    geom = el.geometry
    if isinstance(geom, Polygon3D):
        return np.asarray(geom.points[:, :2], dtype=np.float64)
    return None


def _edge_endpoints(el: MapElement) -> np.ndarray | None:
    """Return the ``(2, 2)`` endpoint xy from ``attributes.endpoints_utm``, or None."""
    attrs = el.attributes or {}
    endpoints = attrs.get("endpoints_utm")
    if endpoints is None:
        return None
    arr = np.asarray(endpoints, dtype=np.float64)
    if arr.shape != (2, 2):
        return None
    return arr


def _endpoint_pair_distance(p: np.ndarray, g: np.ndarray) -> float:
    """Sum-of-paired-endpoint-distances under the better of the two orderings."""
    direct = np.linalg.norm(p[0] - g[0]) + np.linalg.norm(p[1] - g[1])
    swapped = np.linalg.norm(p[0] - g[1]) + np.linalg.norm(p[1] - g[0])
    return float(min(direct, swapped))


def _pr_re_f1(*, tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    re = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * pr * re / (pr + re) if (pr + re) > 0 else 0.0
    return float(pr), float(re), float(f1)


def compute_per_sample_metrics(
    predictions: Iterable[MapElement],
    gt_elements: Iterable[MapElement],
    thresholds: MatchThresholds = DEFAULT_THRESHOLDS,
) -> dict[str, float]:
    """Per-class + topology metrics for a single sample, in one flat dict.

    Combines :func:`per_class_pr_re_f1` with :func:`topology_edge_pr_re_f1` and re-namespaces
    the topology keys under ``<metric>/topology_<relation_type>`` so they don't collide with
    per-kind line / polygon kinds in the merged dict.

    Both ``BranchTrainer.validate()`` and ``scripts/evaluate.py`` call this — keeping the
    namespacing convention defined exactly once.
    """
    out = per_class_pr_re_f1(predictions, gt_elements, thresholds=thresholds)
    for ek, ev in topology_edge_pr_re_f1(predictions, gt_elements, thresholds=thresholds).items():
        metric, name = ek.split("/", 1)
        out[f"{metric}/topology_{name}"] = ev
    return out


def aggregate_metric_dicts(per_sample: list[dict[str, float]]) -> dict[str, float]:
    """Mean each metric across samples. Missing keys are skipped (not zero-imputed)."""
    if not per_sample:
        return {}
    sums: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for d in per_sample:
        for k, v in d.items():
            sums[k] += float(v)
            counts[k] += 1
    return {k: sums[k] / counts[k] for k in sums}


__all__ = [
    "DEFAULT_THRESHOLDS",
    "MatchThresholds",
    "aggregate_metric_dicts",
    "compute_per_sample_metrics",
    "per_class_pr_re_f1",
    "topology_edge_pr_re_f1",
]
