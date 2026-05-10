"""Tests for ``training.metrics`` — per-class + topology-edge precision / recall / F1."""
from __future__ import annotations

import numpy as np
import pytest

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Point3D, Polygon3D, Polyline3D
from training.metrics import (
    DEFAULT_THRESHOLDS,
    MatchThresholds,
    aggregate_metric_dicts,
    compute_per_sample_metrics,
    per_class_pr_re_f1,
    topology_edge_pr_re_f1,
)


def _line(start_xy, end_xy, kind="solid") -> MapElement:
    pts = np.array([[start_xy[0], start_xy[1], 0.0], [end_xy[0], end_xy[1], 0.0]], dtype=np.float64)
    return MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=pts),
        attributes={"kind": kind},
    )


def _curb(start_xy, end_xy) -> MapElement:
    pts = np.array([[start_xy[0], start_xy[1], 0.0], [end_xy[0], end_xy[1], 0.0]], dtype=np.float64)
    return MapElement(
        element_type=ElementType.CURB,
        geometry=Polyline3D(points=pts),
    )


def _polygon(corners_xy, kind="pedestrian_crossing") -> MapElement:
    pts = np.array([[x, y, 0.0] for x, y in corners_xy], dtype=np.float64)
    return MapElement(
        element_type=ElementType.MARKING_POLYGON,
        geometry=Polygon3D(points=pts),
        attributes={"kind": kind},
    )


def _edge(p0_xy, p1_xy, relation_type="successor") -> MapElement:
    return MapElement(
        element_type=ElementType.RELATION,
        geometry=Point3D(x=0.0, y=0.0, z=0.0),
        attributes={"relation_type": relation_type, "endpoints_utm": [list(p0_xy), list(p1_xy)]},
    )


class TestPerClassMetric:
    def test_perfect_match_lines_gives_f1_one(self):
        gts = [
            _line((0, 0), (10, 0), "solid"),
            _line((0, 5), (10, 5), "solid"),
            _line((0, 10), (10, 10), "dashed"),
            _line((0, 15), (10, 15), "dashed"),
            _line((0, 20), (10, 20), "stop_line"),
        ]
        # Predictions are within 0.1 m of GT (well under default 0.5 m line threshold).
        preds = [
            _line((0, 0.05), (10, 0.05), "solid"),
            _line((0, 5.05), (10, 5.05), "solid"),
            _line((0, 10.05), (10, 10.05), "dashed"),
            _line((0, 15.05), (10, 15.05), "dashed"),
            _line((0, 20.05), (10, 20.05), "stop_line"),
        ]
        metrics = per_class_pr_re_f1(preds, gts)
        for kind in ("solid", "dashed", "stop_line"):
            assert metrics[f"f1/{kind}"] == pytest.approx(1.0)
            assert metrics[f"pr/{kind}"] == pytest.approx(1.0)
            assert metrics[f"re/{kind}"] == pytest.approx(1.0)

    def test_random_predictions_give_f1_zero(self):
        gts = [_line((0, 0), (10, 0), "solid") for _ in range(5)]
        # Predictions are 100 m away — well outside the 0.5 m matching threshold.
        preds = [_line((1000 + i, 1000), (1010 + i, 1000), "solid") for i in range(5)]
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["f1/solid"] == 0.0
        assert metrics["pr/solid"] == 0.0
        assert metrics["re/solid"] == 0.0

    def test_partial_match_partial_f1(self):
        gts = [_line((0, 0), (10, 0), "solid"), _line((0, 5), (10, 5), "solid")]
        # First pred matches, second is far away. → tp=1, fp=1, fn=1 → pr=re=0.5 → f1=0.5
        preds = [_line((0, 0.05), (10, 0.05), "solid"), _line((1000, 1000), (1010, 1000), "solid")]
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["pr/solid"] == pytest.approx(0.5)
        assert metrics["re/solid"] == pytest.approx(0.5)
        assert metrics["f1/solid"] == pytest.approx(0.5)

    def test_polygon_iou_match(self):
        # Two unit squares — same location → IoU 1.0; offset by 0.1 → IoU > 0.3 (still matches).
        gt_corners = [(0, 0), (1, 0), (1, 1), (0, 1)]
        gts = [_polygon(gt_corners, "pedestrian_crossing")]
        preds = [_polygon([(0.1, 0.1), (1.1, 0.1), (1.1, 1.1), (0.1, 1.1)], "pedestrian_crossing")]
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["f1/pedestrian_crossing"] == pytest.approx(1.0)

    def test_polygon_iou_no_match_when_disjoint(self):
        gts = [_polygon([(0, 0), (1, 0), (1, 1), (0, 1)], "chevron")]
        preds = [_polygon([(10, 10), (11, 10), (11, 11), (10, 11)], "chevron")]
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["f1/chevron"] == 0.0

    def test_degenerate_polygon_does_not_crash_metric(self):
        """Pin: a 2-point or collinear polygon must NOT crash the IoU computation.

        Pre-fix the metric called ``shapely.geometry.Polygon`` on raw coords; a polygon
        with < 3 unique vertices raised ``ValueError: A linearring requires at least 4
        coordinates``, which propagated up and killed the whole validation pass —
        observed mid-training when the unified-seg head's ``contour_to_polygons``
        returned a degenerate shape after ``approxPolyDP`` collapse. Post-fix the
        metric returns 0.0 for the pair and continues; the head also filters
        degenerates at emission time.
        """
        gts = [_polygon([(0, 0), (1, 0), (1, 1), (0, 1)], "pedestrian_crossing")]
        # 2 unique vertices — collapses to a segment, would crash shapely.
        preds = [_polygon([(0, 0), (1, 0)], "pedestrian_crossing")]
        # Should not raise; degenerate prediction contributes 0.0 IoU → no match.
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["f1/pedestrian_crossing"] == 0.0

    def test_curbs_use_their_own_threshold(self):
        gts = [_curb((0, 0), (10, 0))]
        # Curb predictions are bucketed under their element-type value when no kind is set.
        preds = [_curb((0, 0.4), (10, 0.4))]
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["f1/curb"] == pytest.approx(1.0)

    def test_kind_must_match_for_match(self):
        # Same geometry but different kind → counted in different buckets, both F1=0.
        gts = [_line((0, 0), (10, 0), "solid")]
        preds = [_line((0, 0.05), (10, 0.05), "dashed")]
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["f1/solid"] == 0.0
        assert metrics["f1/dashed"] == 0.0
        assert metrics["pr/dashed"] == 0.0  # 0 GT in dashed bucket
        assert metrics["re/solid"] == 0.0  # 0 pred in solid bucket

    def test_unrelated_element_types_are_ignored(self):
        # An aerial element (POLE) leaks into the prediction list — it should be filtered out.
        gts = [_line((0, 0), (10, 0), "solid")]
        preds = [
            _line((0, 0.05), (10, 0.05), "solid"),
            MapElement(
                element_type=ElementType.POLE,
                geometry=Point3D(x=0.0, y=0.0, z=0.0),
            ),
        ]
        metrics = per_class_pr_re_f1(preds, gts)
        assert metrics["f1/solid"] == pytest.approx(1.0)
        # No keys for POLE.
        assert all(not k.endswith("/pole") for k in metrics)

    def test_empty_inputs(self):
        assert per_class_pr_re_f1([], []) == {}


class TestTopologyEdgeMetric:
    def test_y_junction_perfect_match(self):
        # A Y-junction: 2 GT successor edges fanning from (0,0) to (5,5) and (5,-5).
        gts = [
            _edge((0, 0), (5, 5), "successor"),
            _edge((0, 0), (5, -5), "successor"),
        ]
        # Predictions sit within 0.2 m of GT endpoints — well under 2 m threshold.
        preds = [
            _edge((0.1, 0.1), (5.1, 5.1), "successor"),
            _edge((0.1, -0.1), (5.1, -5.1), "successor"),
        ]
        metrics = topology_edge_pr_re_f1(preds, gts)
        assert metrics["f1/successor"] == pytest.approx(1.0)

    def test_y_junction_random_predictions(self):
        gts = [_edge((0, 0), (5, 5), "successor"), _edge((0, 0), (5, -5), "successor")]
        # Predictions at 1000 m offset — outside threshold.
        preds = [_edge((1000, 1000), (1005, 1005), "successor"), _edge((1000, 1000), (1005, 995), "successor")]
        metrics = topology_edge_pr_re_f1(preds, gts)
        assert metrics["f1/successor"] == 0.0

    def test_relation_type_must_match(self):
        gts = [_edge((0, 0), (5, 5), "successor")]
        preds = [_edge((0.1, 0.1), (5.1, 5.1), "merge")]
        metrics = topology_edge_pr_re_f1(preds, gts)
        assert metrics["f1/successor"] == 0.0
        assert metrics["f1/merge"] == 0.0

    def test_endpoint_swap_still_matches(self):
        # GT goes (0,0) → (5,5); pred goes (5,5) → (0,0). Swap-aware distance handles this.
        gts = [_edge((0, 0), (5, 5), "successor")]
        preds = [_edge((5, 5), (0, 0), "successor")]
        metrics = topology_edge_pr_re_f1(preds, gts)
        assert metrics["f1/successor"] == pytest.approx(1.0)

    def test_edge_without_endpoints_is_skipped(self):
        # GT edge missing endpoints_utm → skipped (the GT taxonomy doesn't always carry geometry).
        gt_no_endpoints = MapElement(
            element_type=ElementType.RELATION,
            geometry=Point3D(x=0.0, y=0.0, z=0.0),
            attributes={"relation_type": "successor"},
        )
        preds = [_edge((0, 0), (5, 5), "successor")]
        metrics = topology_edge_pr_re_f1(preds, [gt_no_endpoints])
        assert metrics["f1/successor"] == 0.0
        assert metrics["pr/successor"] == 0.0

    def test_empty_inputs(self):
        assert topology_edge_pr_re_f1([], []) == {}


class TestThresholdConfig:
    def test_custom_threshold_blocks_match(self):
        gts = [_line((0, 0), (10, 0), "solid")]
        preds = [_line((0, 0.4), (10, 0.4), "solid")]  # 0.4 m offset
        # Default 0.5 m threshold: matches.
        m_default = per_class_pr_re_f1(preds, gts)
        assert m_default["f1/solid"] == pytest.approx(1.0)
        # Tightened 0.1 m threshold: doesn't match.
        tight = MatchThresholds(line_distance_m=0.1)
        m_tight = per_class_pr_re_f1(preds, gts, thresholds=tight)
        assert m_tight["f1/solid"] == 0.0


class TestAggregate:
    def test_aggregate_means_across_samples(self):
        per_sample = [
            {"f1/solid": 1.0, "pr/solid": 1.0, "re/solid": 1.0},
            {"f1/solid": 0.0, "pr/solid": 0.0, "re/solid": 0.0},
            {"f1/solid": 0.5, "pr/solid": 0.5, "re/solid": 0.5},
        ]
        agg = aggregate_metric_dicts(per_sample)
        assert agg["f1/solid"] == pytest.approx(0.5)
        assert agg["pr/solid"] == pytest.approx(0.5)

    def test_aggregate_skips_missing_keys(self):
        per_sample = [{"f1/solid": 1.0}, {"f1/dashed": 0.5}]
        agg = aggregate_metric_dicts(per_sample)
        assert agg["f1/solid"] == pytest.approx(1.0)  # only one sample contributed
        assert agg["f1/dashed"] == pytest.approx(0.5)

    def test_aggregate_empty(self):
        assert aggregate_metric_dicts([]) == {}


class TestComputePerSampleMetrics:
    def test_combines_per_class_and_topology_with_namespacing(self):
        """A sample with both line + topology GT/preds gets both metric families,
        with topology keys re-namespaced under ``<metric>/topology_<relation_type>``.
        """
        gts = [
            _line((0, 0), (10, 0), "solid"),
            _edge((0, 0), (5, 5), "successor"),
        ]
        preds = [
            _line((0, 0.05), (10, 0.05), "solid"),
            _edge((0.1, 0.1), (5.1, 5.1), "successor"),
        ]
        out = compute_per_sample_metrics(preds, gts)
        # Per-class line keys keep the bare ``<metric>/<kind>`` form.
        assert "f1/solid" in out
        assert out["f1/solid"] == pytest.approx(1.0)
        # Topology keys are re-namespaced — and must NOT appear under ``f1/successor``.
        assert "f1/topology_successor" in out
        assert out["f1/topology_successor"] == pytest.approx(1.0)
        assert "f1/successor" not in out

    def test_empty_inputs(self):
        assert compute_per_sample_metrics([], []) == {}
