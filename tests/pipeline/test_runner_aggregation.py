"""End-to-end aggregation smoke tests for ``PipelineRunner``.

Exercises the ``AggregationConfig`` integration in ``runner.py``: a stub head exposing
``forward_dense`` is consumed by the aggregator, the per-sample masks are accumulated
into a UTM raster, polylines are extracted and routed through the confidence threshold,
and the resulting "aggregated_<class>" elements show up in the OSM export + the review /
export queues.

The aggregator's accumulator + extractor + stitcher primitives have direct unit tests in
``tests/aggregation/`` — this file pins the wiring at the runner level: the aggregator is
built when ``aggregation.enabled=True``, ``add_sample`` is called for each sample, and
``finalize`` runs after the per-sample loop.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import Dataset

from _fixtures import empty_pc, pose
from branches.base import QueryHead
from confidence.router import ConfidenceRouter  # noqa: F401  imported for runner side-effects
from core.confidence import ThresholdConfig
from core.element import MapElement
from core.element_types import ElementType
from data.sample import Sample
from export.lanelet2 import Lanelet2Exporter
from loaders.bev_image import BEV_SIZE_PX
from pipeline.runner import AggregationConfig, PipelineRunner, RunnerConfig
from review.queue import ReviewQueue


class _DenseStubDataset(Dataset):
    """Three samples spaced 5 m apart along UTM east — small enough to land in one tile."""

    def __init__(self, n: int = 3) -> None:
        self.n = n

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, i: int) -> Sample:
        return Sample(
            sample_pose=pose(x_utm=50.0 + i * 5.0, y_utm=50.0, yaw_deg=0.0,
                             sample_id=i, run_name="STUB"),
            point_cloud=empty_pc(),
            voxel_grid=None,
            bev_image=np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8),
            gt_elements=None,
        )


class _DenseStubHead(QueryHead):
    """Tiny head exposing both ``forward_inference`` (per-sample, empty) and
    ``forward_dense`` (returns one strong horizontal line on the ``lane`` channel).

    The horizontal line at row=BEV_SIZE_PX//2 maps to a VRF y=0 east-west polyline,
    which after multi-frame max-aggregation extracts as a single ``LANE`` MapElement
    tagged ``source.head=aggregated_lane``.
    """

    name = "dense_stub"
    output_element_types = (ElementType.LANE,)
    attend_to: list[str] = ["ground"]
    requires_branch_features: bool = False
    classes: list[str] = ["lane"]

    def __init__(self) -> None:
        super().__init__()
        self._param = nn.Parameter(torch.zeros(1))

    def compute_loss(self, features_per_branch, samples):
        return torch.zeros((), requires_grad=True) + self._param.sum() * 0.0

    def forward_inference(self, features_per_branch, sample):
        return []

    def forward_dense(self, features_per_branch, sample):
        mask = np.zeros((BEV_SIZE_PX, BEV_SIZE_PX), dtype=np.float32)
        mask[BEV_SIZE_PX // 2, :] = 0.95
        return {"lane": mask}


_DenseStubHead.__abstractmethods__ = frozenset()


def _build_runner(tmp_path: Path, *, aggregation: AggregationConfig) -> PipelineRunner:
    """Construct a runner with the dense-stub head + dataset + a Lanelet2 exporter."""
    dataset = _DenseStubDataset(n=3)
    exporter = Lanelet2Exporter(source_crs="EPSG:32632")
    config = RunnerConfig(
        dataset_name="stub",
        branch_names=[],
        exporter_names=["lanelet2"],
        thresholds=ThresholdConfig(default=0.3),  # below the head's 0.95 mask value
        out_dir=tmp_path,
        skip_branch_inference=False,
        aggregation=aggregation,
    )
    return PipelineRunner(
        dataset=dataset,
        branches=[],
        exporters=[exporter],
        config=config,
        heads=[_DenseStubHead()],
    )


def _read_queue_sources(queue_path: Path) -> list[str]:
    """Read every line of ``queue.jsonl`` and return its ``source.head`` values."""
    if not queue_path.exists():
        return []
    return [el.source.head if el.source else "" for el in ReviewQueue(queue_path)]


def test_runner_aggregation_emits_aggregated_elements_in_export(tmp_path: Path):
    """With ``aggregation.enabled=True`` (and the stub head's strong mask), the aggregated
    ``LANE`` element must reach the OSM export — pinning that the runner builds the
    aggregator, calls ``add_sample`` per sample, and runs ``finalize`` before exporting.
    """
    runner = _build_runner(
        tmp_path,
        aggregation=AggregationConfig(
            enabled=True,
            tile_size_m=100.0,
            halo_m=5.0,
            confidence_threshold=0.5,
            stitch_distance_m=1.0,
            emit_per_sample=False,
        ),
    )
    runner.run()

    osm_path = tmp_path / "export" / "lanelet2" / "hd_map.osm"
    assert osm_path.exists()
    # ``aggregated=True`` is added to ``attributes`` ONLY by the aggregator path
    # (``extract_polylines_from_tile`` → ``make_seg_map_element(extra_attrs={"aggregated": True})``).
    # The per-sample head's ``forward_inference`` doesn't set this. Its presence proves the
    # aggregator built, ran, extracted, and reached the exporter — parse the XML rather than
    # substring-matching to avoid lxml attribute-order brittleness.
    from lxml import etree
    tree = etree.parse(str(osm_path))
    tag_keys = {t.get("k") for t in tree.iter("tag")}
    assert "hd_map_pipeline:attr:aggregated" in tag_keys, (
        f"OSM export missing ``aggregated`` tag — aggregator did not feed elements to the "
        f"exporter; saw tag keys: {sorted(tag_keys)}"
    )
    kind_values = {t.get("v") for t in tree.iter("tag") if t.get("k") == "hd_map_pipeline:attr:kind"}
    assert "lane" in kind_values, (
        f"OSM export missing the aggregated lane's ``kind=lane`` tag; saw kinds: {kind_values}"
    )


def test_runner_aggregation_default_emit_per_sample_false_skips_per_sample_queue(tmp_path: Path):
    """With ``emit_per_sample=False`` (the default) the per-sample queue contains only
    the aggregated elements from ``finalize`` — no per-sample MapElements are routed.

    Pin: per-sample elements would have ``source.head="dense_stub"`` (the stub's ``name``);
    aggregated ones have ``source.head="aggregated_<class>"``. The queue must show only
    the latter (or be empty, if no element fell below the threshold).
    """
    # Use a head whose ``forward_inference`` returns LOW-confidence per-sample elements
    # (would land in REVIEW queue) — so we can prove emit_per_sample=False suppresses
    # them rather than vacuously passing on an empty per-sample output.
    class _LowConfidencePerSampleHead(_DenseStubHead):
        name = "low_conf_stub"

        def forward_inference(self, features_per_branch, sample):
            from core.element import SourceInfo
            from core.geometry import Polyline3D

            return [MapElement(
                element_type=ElementType.LANE,
                geometry=Polyline3D(points=np.array([[0.5, 0.0, 0.0], [1.5, 0.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "lane"},
                confidence=0.05,  # below the default 0.3 threshold → would go to REVIEW
                source=SourceInfo(branch="", head="low_conf_stub", sample_id=str(sample.sample_pose.sample_id)),
            )]

    _LowConfidencePerSampleHead.__abstractmethods__ = frozenset()

    dataset = _DenseStubDataset(n=3)
    exporter = Lanelet2Exporter(source_crs="EPSG:32632")
    config = RunnerConfig(
        dataset_name="stub",
        branch_names=[],
        exporter_names=["lanelet2"],
        thresholds=ThresholdConfig(default=0.3),
        out_dir=tmp_path,
        skip_branch_inference=False,
        aggregation=AggregationConfig(
            enabled=True, tile_size_m=100.0, halo_m=5.0,
            confidence_threshold=0.5, stitch_distance_m=1.0,
            emit_per_sample=False,
        ),
    )
    runner = PipelineRunner(
        dataset=dataset, branches=[], exporters=[exporter],
        config=config, heads=[_LowConfidencePerSampleHead()],
    )
    runner.run()

    queue_path = tmp_path / "review" / "queue.jsonl"
    sources = _read_queue_sources(queue_path)
    # The low-confidence per-sample elements would normally land in REVIEW (queue.jsonl)
    # — but emit_per_sample=False must suppress them entirely. Any entries that DO appear
    # must be aggregated (would only happen if the aggregator's output dropped below
    # threshold, which it shouldn't here, so list is typically empty).
    assert not any(s == "low_conf_stub" for s in sources), (
        f"emit_per_sample=False must suppress per-sample REVIEW entries; saw: {sources}"
    )
    assert all(not s or s.startswith("aggregated_") for s in sources), (
        f"non-aggregated entries leaked into the queue: {sources}"
    )


def test_runner_aggregation_emit_per_sample_true_keeps_both_paths(tmp_path: Path):
    """With ``emit_per_sample=True`` the queue / export carries BOTH per-sample MapElements
    (the head's ``forward_inference`` output) AND the aggregated ones (from ``finalize``).

    Use a stub whose ``forward_inference`` actually emits something so we can detect it.
    """
    class _DualStubHead(_DenseStubHead):
        name = "dual_stub"

        def forward_inference(self, features_per_branch, sample):
            from core.element import SourceInfo
            from core.geometry import Polyline3D

            return [MapElement(
                element_type=ElementType.LANE,
                geometry=Polyline3D(points=np.array([[1.0, 0.0, 0.0], [2.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "lane"},
                confidence=0.9,  # above threshold so it lands in export, not review
                source=SourceInfo(branch="", head="dual_stub", sample_id=str(sample.sample_pose.sample_id)),
            )]

    _DualStubHead.__abstractmethods__ = frozenset()

    dataset = _DenseStubDataset(n=3)
    exporter = Lanelet2Exporter(source_crs="EPSG:32632")
    config = RunnerConfig(
        dataset_name="stub",
        branch_names=[],
        exporter_names=["lanelet2"],
        thresholds=ThresholdConfig(default=0.3),
        out_dir=tmp_path,
        skip_branch_inference=False,
        aggregation=AggregationConfig(
            enabled=True,
            tile_size_m=100.0,
            halo_m=5.0,
            confidence_threshold=0.5,
            stitch_distance_m=1.0,
            emit_per_sample=True,
        ),
    )
    runner = PipelineRunner(
        dataset=dataset, branches=[], exporters=[exporter],
        config=config, heads=[_DualStubHead()],
    )
    results = runner.run()

    # Per-sample export sets must each contain the dual_stub element (3 samples → 3 elements).
    per_sample_total = sum(len(r.export_set) for r in results)
    assert per_sample_total == 3, (
        f"emit_per_sample=True must surface per-sample MapElements ({per_sample_total} != 3)"
    )

    # The OSM export must show both per-sample (from dual_stub) AND aggregated entries.
    from lxml import etree
    tree = etree.parse(str(tmp_path / "export" / "lanelet2" / "hd_map.osm"))
    way_count = sum(1 for _ in tree.iter("way"))
    # Per-sample (3 short lanes) + aggregated (≥ 1 long lane) ⇒ ≥ 4 ways. Without
    # aggregation we'd have exactly 3.
    assert way_count >= 4, (
        f"emit_per_sample=True must keep BOTH per-sample and aggregated ways in OSM "
        f"(got {way_count}); aggregation appears to have suppressed the per-sample path"
    )
    # And specifically: at least one ``<way>`` carries ``aggregated=True`` (aggregated path)
    # AND at least one does not (per-sample path).
    aggregated_ways = [
        w for w in tree.iter("way")
        if any(t.get("k") == "hd_map_pipeline:attr:aggregated" for t in w.findall("tag"))
    ]
    non_aggregated_ways = [
        w for w in tree.iter("way")
        if not any(t.get("k") == "hd_map_pipeline:attr:aggregated" for t in w.findall("tag"))
    ]
    assert aggregated_ways, "no aggregated way in OSM"
    assert non_aggregated_ways, "no per-sample way in OSM"


def test_runner_aggregation_disabled_skips_aggregator_build(tmp_path: Path):
    """With ``aggregation.enabled=False`` (the default) no aggregator is built — the
    per-sample ``forward_inference`` path is the only source of MapElements.

    Regression guard: the runner must not call ``forward_dense`` when aggregation is
    off, otherwise heads that don't implement it would crash on the import / no-op flow.
    """
    runner = _build_runner(
        tmp_path,
        aggregation=AggregationConfig(enabled=False),
    )
    results = runner.run()

    # The dense-stub's ``forward_inference`` returns []; with aggregation off there's
    # nothing else producing MapElements either, so per-sample export is empty.
    assert sum(len(r.export_set) for r in results) == 0
    # OSM exporter still runs (writes an empty document).
    assert (tmp_path / "export" / "lanelet2" / "hd_map.osm").exists()
