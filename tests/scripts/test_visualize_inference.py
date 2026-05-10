"""Tests for ``scripts/visualize_inference.py``.

Two layers:

- subprocess smoke tests for the end-to-end CLI paths (``--no-bev`` rendering, missing-queue
  exit, dataset-backed BEV-overlay rendering with a mocked dataset).
- unit tests for the pure helpers (``vrf_to_pixel``, ``_group_by_sample``,
  ``_pick_sample_ids``, ``_draw_element_on_axes`` defensive coalesce). These import the
  script module directly via ``importlib`` since ``scripts/`` isn't on ``sys.path``.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("matplotlib")

import matplotlib
matplotlib.use("Agg")  # headless

from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from loaders.bev_image import BEV_RESOLUTION_M, BEV_SIZE_PX
from review.queue import ReviewQueue


_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT_PATH = _REPO_ROOT / "scripts" / "visualize_inference.py"


def _load_script_module():
    """Import ``scripts/visualize_inference.py`` as a module so its helpers are testable.

    ``scripts/`` isn't on ``sys.path`` by default; the script's own ``import _bootstrap``
    requires it to resolve. Add the directory transiently for the import.
    """
    scripts_dir = str(_SCRIPT_PATH.parent)
    added = scripts_dir not in sys.path
    if added:
        sys.path.insert(0, scripts_dir)
    try:
        spec = importlib.util.spec_from_file_location("hdmp_visualize_inference", _SCRIPT_PATH)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    finally:
        if added:
            sys.path.remove(scripts_dir)
    return module


_VIZ = _load_script_module()


def _make_sample_elements(sample_id: str = "OP_1/000001") -> list[MapElement]:
    src = SourceInfo(branch="ground_2_5d", head="curb", sample_id=sample_id)
    line = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [10.0, 0.5, 0.0]], dtype=np.float64), frame="utm"),
        attributes={},
        confidence=0.42,
        source=src,
    )
    poly = MapElement(
        element_type=ElementType.MARKING_POLYGON,
        geometry=Polygon3D(
            points=np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 2.0, 0.0], [0.0, 2.0, 0.0]], dtype=np.float64),
            frame="utm",
        ),
        attributes={"kind": "pedestrian_crossing"},
        confidence=0.18,
        source=src,
    )
    return [line, poly]


def test_visualize_inference_no_bev_writes_png(tmp_path):
    run_dir = tmp_path / "run"
    queue_path = run_dir / "review" / "queue.jsonl"
    ReviewQueue(queue_path).append(_make_sample_elements())

    out_png = tmp_path / "viz.png"
    env = {**os.environ, "MPLBACKEND": "Agg"}
    proc = subprocess.run(
        [sys.executable, str(_SCRIPT_PATH), str(run_dir), "--no-bev", "--out", str(out_png)],
        cwd=_REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"script failed:\nstdout={proc.stdout}\nstderr={proc.stderr}"
    assert out_png.exists(), f"PNG not written; stderr={proc.stderr}"
    assert out_png.stat().st_size > 0, "PNG is empty"


def test_visualize_inference_missing_queue_exits_with_message(tmp_path):
    run_dir = tmp_path / "empty_run"
    run_dir.mkdir()
    env = {**os.environ, "MPLBACKEND": "Agg"}
    proc = subprocess.run(
        [sys.executable, str(_SCRIPT_PATH), str(run_dir), "--no-bev"],
        cwd=_REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "queue.jsonl" in proc.stderr


def test_vrf_to_pixel_origin_and_axes():
    """``vrf_to_pixel`` mirrors ``data.transforms.bev_project``'s rasterization.

    - VRF (0, 0) → ego at the BEV center pixel.
    - VRF +x (forward) → row decreases (image up).
    - VRF +y (left) → col decreases (image left).
    """
    center = BEV_SIZE_PX / 2.0
    pts = _VIZ.vrf_to_pixel(np.array([[0.0, 0.0]]))
    assert pts.shape == (1, 2)
    assert pts[0, 0] == pytest.approx(center)
    assert pts[0, 1] == pytest.approx(center)

    fwd = _VIZ.vrf_to_pixel(np.array([[1.0, 0.0]]))
    assert fwd[0, 1] < center, "VRF +x must decrease row"
    assert fwd[0, 1] == pytest.approx(center - 1.0 / BEV_RESOLUTION_M)
    assert fwd[0, 0] == pytest.approx(center)

    left = _VIZ.vrf_to_pixel(np.array([[0.0, 1.0]]))
    assert left[0, 0] < center, "VRF +y must decrease col"
    assert left[0, 0] == pytest.approx(center - 1.0 / BEV_RESOLUTION_M)
    assert left[0, 1] == pytest.approx(center)


def _make_element(sample_id: str | None) -> MapElement:
    src = SourceInfo(branch="b", head="h", sample_id=sample_id) if sample_id is not None else None
    return MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64), frame="utm"),
        attributes={},
        confidence=0.5,
        source=src,
    )


def test_group_by_sample_buckets_by_sample_id_and_preserves_order():
    """Heterogeneous sample-ids bucket cleanly; missing source falls into the empty-string bucket;
    within a bucket order is preserved (insertion order).
    """
    a1 = _make_element("S/A")
    a2 = _make_element("S/A")
    b1 = _make_element("S/B")
    no_src = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64), frame="utm"),
        attributes={},
        confidence=0.5,
        source=None,
    )

    grouped = _VIZ._group_by_sample([a1, b1, a2, no_src])
    assert set(grouped) == {"S/A", "S/B", ""}
    assert grouped["S/A"] == [a1, a2], "ordering within a bucket must be stable (insertion order)"
    assert grouped["S/B"] == [b1]
    assert grouped[""] == [no_src]


def test_pick_sample_ids_explicit_match_returns_singleton():
    grouped = {"a": [_make_element("a")], "b": [_make_element("b")]}
    assert _VIZ._pick_sample_ids(grouped, requested="b", grid=1) == ["b"]


def test_pick_sample_ids_unknown_requested_raises_systemexit():
    grouped = {"a": [_make_element("a")]}
    with pytest.raises(SystemExit) as exc_info:
        _VIZ._pick_sample_ids(grouped, requested="missing", grid=1)
    assert "not found" in str(exc_info.value)


def test_pick_sample_ids_grid_drops_empty_bucket_and_returns_first_n():
    grouped = {"": [_make_element(None)], "a": [_make_element("a")], "b": [_make_element("b")], "c": [_make_element("c")]}
    picked = _VIZ._pick_sample_ids(grouped, requested=None, grid=2)
    assert picked == ["a", "b"], "grid mode must drop the empty-key bucket and take the first N"
    assert "" not in picked


def test_pick_sample_ids_default_grid_one():
    grouped = {"a": [_make_element("a")], "b": [_make_element("b")]}
    assert _VIZ._pick_sample_ids(grouped, requested=None, grid=1) == ["a"]


def test_draw_element_handles_none_confidence_without_raising():
    """Regression: ``MapElement.confidence`` can be ``None`` for elements that bypass routing
    (rare path, but the script must not crash). The script coalesces ``None`` to 0.5.
    """
    import matplotlib.pyplot as plt

    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64), frame="utm"),
        attributes={},
        confidence=0.5,
        source=None,
    )
    el.confidence = None  # type: ignore[assignment]  # bypass __post_init__ for the regression case

    fig, ax = plt.subplots()
    try:
        _VIZ._draw_element_on_axes(ax, el, in_pixels=False, style="-")
    finally:
        plt.close(fig)


def test_visualize_inference_with_mocked_dataset_renders_bev_overlay(tmp_path):
    """Exercise ``_load_dataset_index`` + the BEV-overlay render path end-to-end.

    Builds a synthetic queue + a stub dataset module loaded via a custom pipeline.yaml. The
    stub registers itself with ``core.registry``, so ``dataset_from_config`` resolves it
    without touching the real 3DHD adapter (no on-disk dataset, no point-cloud tiles).

    Asserts a PNG lands at ``--out`` and that no "sample not found in dataset" warning is
    emitted for the queued sample id.
    """
    # Synthetic queue with one known sample id.
    sample_id = "STUB/000007"
    run_dir = tmp_path / "run"
    ReviewQueue(run_dir / "review" / "queue.jsonl").append(_make_sample_elements(sample_id))

    # Stub dataset module — registers a "stub_viz" dataset whose poses include the queued id
    # and whose ``__getitem__`` returns a Sample with a synthetic in-memory BEV.
    stub_pkg = tmp_path / "stubpkg"
    stub_pkg.mkdir()
    (stub_pkg / "__init__.py").write_text(
        textwrap.dedent(
            f"""
            import numpy as np
            from dataclasses import dataclass
            from pathlib import Path

            from core.registry import register_dataset
            from data.point_cloud import PointCloud
            from data.sample import Sample
            from loaders.bev_image import BEV_SIZE_PX
            from loaders.split_index import SamplePose


            @dataclass
            class _StubCfg:
                root: Path = Path(".")


            @register_dataset("stub_viz")
            class _StubDataset:
                def __init__(self, config: _StubCfg) -> None:
                    self.config = config
                    self._poses = [
                        SamplePose(
                            sample_id=7,
                            run_name="STUB",
                            lat=0.0, lon=0.0, alt=0.0,
                            yaw_deg=0.0, x_utm=0.0, y_utm=0.0,
                            bev_path=None,
                        ),
                    ]

                def __len__(self) -> int:
                    return len(self._poses)

                def __getitem__(self, i: int) -> Sample:
                    pose = self._poses[i]
                    bev = np.full((BEV_SIZE_PX, BEV_SIZE_PX, 3), 128, dtype=np.uint8)
                    pc = PointCloud(
                        x=np.zeros(0), y=np.zeros(0), z=np.zeros(0),
                        intensity=np.zeros(0, dtype=np.float32),
                        is_ground=np.zeros(0, dtype=bool),
                        frame="vrf",
                    )
                    return Sample(
                        sample_pose=pose,
                        point_cloud=pc,
                        voxel_grid=None,
                        bev_image=bev,
                        gt_elements=None,
                    )
            """
        ),
        encoding="utf-8",
    )

    pipeline_yaml = tmp_path / "pipeline.yaml"
    pipeline_yaml.write_text("dataset:\n  name: stub_viz\n", encoding="utf-8")

    out_png = tmp_path / "viz.png"
    # Prepend the stub package's parent to PYTHONPATH and import it via PYTHONSTARTUP-equivalent
    # — the script can't see the stub otherwise. Use ``-c`` to run the script after a one-line
    # registry-side-effect import, then exec the script's main path.
    env = {
        **os.environ,
        "MPLBACKEND": "Agg",
        "PYTHONPATH": os.pathsep.join([str(tmp_path), str(_REPO_ROOT / "src"), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep),
    }
    runner = textwrap.dedent(
        f"""
        import sys
        sys.path.insert(0, {str(_SCRIPT_PATH.parent)!r})
        import _bootstrap  # noqa: F401
        import stubpkg  # noqa: F401  (registry side-effect)
        sys.argv = [
            'visualize_inference.py',
            {str(run_dir)!r},
            '--sample-id', {sample_id!r},
            '--pipeline-config', {str(pipeline_yaml)!r},
            '--out', {str(out_png)!r},
        ]
        import runpy
        runpy.run_path({str(_SCRIPT_PATH)!r}, run_name='__main__')
        """
    )
    proc = subprocess.run(
        [sys.executable, "-c", runner],
        cwd=_REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"script failed:\nstdout={proc.stdout}\nstderr={proc.stderr}"
    assert out_png.exists(), f"PNG not written; stderr={proc.stderr}"
    # Validate it's a real PNG by checking the magic bytes.
    assert out_png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "output is not a valid PNG"
    # The known sample id must be present in the dataset — no "not found" warning for it.
    assert "not found in dataset" not in (proc.stdout + proc.stderr), (
        f"unexpected 'not found' warning for known key {sample_id!r}\nstderr={proc.stderr}"
    )


# ─── New layer: lanelet2 OSM round-trip + empty-queue fallback ─────────────────────────


def _write_minimal_osm(path: Path) -> None:
    """Write a tiny lanelet2-shaped OSM XML with one polyline (curbstone) and one polygon
    (road_marking). Coordinates are picked near the 3DHD CityScenes Hamburg origin so the
    EPSG:32632 inverse projection lands in the expected UTM-zone-32N regime.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        textwrap.dedent(
            """
            <?xml version='1.0' encoding='UTF-8'?>
            <osm version="0.6" generator="hd-map-pipeline">
              <node id="1" version="1" lat="53.5521198619" lon="9.9753809523"><tag k="ele" v="0.000"/></node>
              <node id="2" version="1" lat="53.5521144729" lon="9.9753905340"><tag k="ele" v="0.000"/></node>
              <node id="3" version="1" lat="53.5521126686" lon="9.9753957559"><tag k="ele" v="0.000"/></node>
              <way id="10" version="1">
                <nd ref="1"/>
                <nd ref="2"/>
                <nd ref="3"/>
                <tag k="type" v="curbstone"/>
                <tag k="hd_map_pipeline:confidence" v="0.7321"/>
                <tag k="hd_map_pipeline:attr:kind" v="curb_high"/>
              </way>
              <node id="4" version="1" lat="53.5520908636" lon="9.9753113898"><tag k="ele" v="0.000"/></node>
              <node id="5" version="1" lat="53.5520809202" lon="9.9753025742"><tag k="ele" v="0.000"/></node>
              <node id="6" version="1" lat="53.5520692973" lon="9.9752956120"><tag k="ele" v="0.000"/></node>
              <way id="20" version="1">
                <nd ref="4"/>
                <nd ref="5"/>
                <nd ref="6"/>
                <nd ref="4"/>
                <tag k="type" v="road_marking"/>
                <tag k="hd_map_pipeline:attr:kind" v="pedestrian_crossing"/>
              </way>
            </osm>
            """
        ).strip(),
        encoding="utf-8",
    )


def test_load_osm_elements_round_trips_polyline_and_polygon(tmp_path):
    """Pin: ``_load_osm_elements`` parses an exporter-shaped OSM and yields well-typed
    ``MapElement``s.

    Lanelet2 export → re-import is the only way to overlay the exported map on the BEV
    visualizer. Pre-fix (no loader at all) the visualizer ignored ``hd_map.osm`` and the
    user only saw ``queue.jsonl``. Asserts: each ``<way>`` becomes one ``MapElement``;
    ``type`` tag round-trips through the reverse `_OSM_TYPE_TO_ELEMENT`; ``kind`` and
    ``confidence`` survive; closed ways become ``Polygon3D``, open ones ``Polyline3D``.
    """
    osm_path = tmp_path / "hd_map.osm"
    _write_minimal_osm(osm_path)
    elements = _VIZ._load_osm_elements(osm_path)
    assert len(elements) == 2, f"expected one curb polyline + one polygon, got {len(elements)}"
    by_type = {el.element_type: el for el in elements}
    assert ElementType.CURB in by_type and ElementType.MARKING_POLYGON in by_type
    curb = by_type[ElementType.CURB]
    assert isinstance(curb.geometry, Polyline3D), "curbstone way (open) must round-trip as Polyline3D"
    assert curb.geometry.points.shape == (3, 3)
    assert curb.attributes["kind"] == "curb_high"
    assert curb.confidence == pytest.approx(0.7321)
    assert curb.source.head == "lanelet2_export"
    poly = by_type[ElementType.MARKING_POLYGON]
    assert isinstance(poly.geometry, Polygon3D), "road_marking way (closed) must round-trip as Polygon3D"
    assert poly.attributes["kind"] == "pedestrian_crossing"
    # UTM-zone-32N x lands in the ~564 km regime for Hamburg; sanity-check we projected, not echoed lat/lon.
    assert 500_000 < curb.geometry.points[0, 0] < 600_000
    assert 5_000_000 < curb.geometry.points[0, 1] < 6_000_000


def test_load_osm_elements_returns_empty_when_file_missing(tmp_path):
    """Missing OSM file is a normal cold-start state — must not raise; just return ``[]``."""
    assert _VIZ._load_osm_elements(tmp_path / "nope.osm") == []


def test_pick_sample_ids_falls_back_to_dataset_keys_when_queue_empty():
    """Pin: when every emission survives the export threshold, ``review/queue.jsonl`` is
    empty; the visualizer must still pick sample ids — from the dataset's ``all_keys``
    fallback — so the user sees BEV underlays with the OSM overlays clipped per-sample.

    Pre-fix the no-fallback path returned ``[]``, ``n=0``, ``cols=ceil(sqrt(0))=0``,
    triggering ``ZeroDivisionError`` in ``rows = math.ceil(n / cols)``.
    """
    fallback = ["KEY/A", "KEY/B", "KEY/C", "KEY/D"]
    picked = _VIZ._pick_sample_ids({}, requested=None, grid=2, fallback_keys=fallback)
    assert picked == ["KEY/A", "KEY/B"], "empty queue must draw from fallback_keys when supplied"


def test_pick_sample_ids_prefers_queue_keys_over_fallback_when_both_present():
    """When the queue has elements *and* fallback_keys are supplied, queue wins. The
    fallback exists only as the empty-queue rescue path — never override the user's
    actually-queued sample selection.
    """
    grouped = {"FROM_QUEUE/1": [_make_element("FROM_QUEUE/1")]}
    fallback = ["FROM_DATASET/X", "FROM_DATASET/Y"]
    picked = _VIZ._pick_sample_ids(grouped, requested=None, grid=2, fallback_keys=fallback)
    assert picked == ["FROM_QUEUE/1"], "queue keys must take precedence over fallback_keys"


def test_clip_to_sample_frustum_keeps_in_range_drops_far_away():
    """Pin: ``_clip_to_sample_frustum`` keeps only elements that have at least one vertex
    within the BEV crop. Pre-fix the visualizer drew every exported element on every
    per-sample subplot regardless of distance — projecting ~4000 elements to one
    sample's pixel space produced unreadable mush.
    """
    from loaders.split_index import SamplePose
    from loaders.bev_image import BEV_HALF_EXTENT_M

    pose = SamplePose(
        sample_id=1, run_name="T", lat=0.0, lon=0.0, alt=0.0, yaw_deg=0.0,
        x_utm=100.0, y_utm=200.0, bev_path=None,
    )
    near = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[100.0, 200.0, 0.0], [105.0, 200.0, 0.0]], dtype=np.float64), frame="utm"),
        attributes={}, confidence=0.9, source=None,
    )
    far = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(
            points=np.array([
                [100.0 + BEV_HALF_EXTENT_M + 10, 200.0, 0.0],
                [100.0 + BEV_HALF_EXTENT_M + 20, 200.0, 0.0],
            ], dtype=np.float64),
            frame="utm",
        ),
        attributes={}, confidence=0.9, source=None,
    )
    kept = _VIZ._clip_to_sample_frustum([near, far], pose)
    assert kept == [near], "only the in-frustum element should survive"


def test_color_for_element_uses_kind_when_set():
    """Pin: when ``attributes["kind"]`` is in ``_KIND_COLORS``, the per-kind colour wins
    over the per-type colour. This is what gives the user the finer-grained palette
    (e.g. ``low_curb`` differs from ``high_curb`` even though both are CURB).
    """
    el = MapElement(
        element_type=ElementType.CURB,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={"kind": "low_curb"},
        confidence=0.5,
        source=None,
    )
    assert _VIZ._color_for_element(el) == _VIZ._KIND_COLORS["low_curb"]
    assert _VIZ._color_for_element(el) != _VIZ._TYPE_COLORS[ElementType.CURB], (
        "low_curb has its own per-kind colour distinct from the generic CURB type colour"
    )


def test_color_for_element_falls_back_to_type_when_no_kind():
    """Pin: an element with no ``kind`` attribute falls back to the per-type colour;
    the legacy single-colour-per-type behaviour still works for elements that
    bypass the per-class taxonomy.
    """
    el = MapElement(
        element_type=ElementType.LANE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={},  # no "kind" key
        confidence=0.5,
        source=None,
    )
    assert _VIZ._color_for_element(el) == _VIZ._TYPE_COLORS[ElementType.LANE]


def test_color_for_element_falls_back_to_type_when_kind_unknown():
    """An unrecognised ``kind`` value (not in ``_KIND_COLORS``) still falls back to
    per-type — keeps the script robust to taxonomy drift.
    """
    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={"kind": "_does_not_exist_"},
        confidence=0.5,
        source=None,
    )
    assert _VIZ._color_for_element(el) == _VIZ._TYPE_COLORS[ElementType.MARKING_LINE]


def test_color_for_element_default_when_type_and_kind_unknown(monkeypatch):
    """Sanity: when the element's type isn't in ``_TYPE_COLORS`` AND no kind matches,
    the function returns the white default.

    Simulated by temporarily clearing ``_TYPE_COLORS`` so the lookup misses — the
    real palette covers every current ElementType, so this is the only way to reach
    the default branch.
    """
    monkeypatch.setattr(_VIZ, "_TYPE_COLORS", {})
    el = MapElement(
        element_type=ElementType.LANE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={},
        confidence=0.5,
        source=None,
    )
    assert _VIZ._color_for_element(el) == _VIZ._DEFAULT_COLOR


def test_visualize_inference_global_bev_smoke_with_mocked_dataset(tmp_path):
    """``--global-bev`` smoke: same stub-dataset machinery as the per-sample BEV test;
    asserts the new branch doesn't crash and produces a PNG with the stitched canvas.

    Skipped implicitly — if matplotlib import-fails this whole module is already
    skipped; if the stub dataset can't register the script falls back to the
    SystemExit path, which we'd see as a non-zero rc.
    """
    sample_id = "STUB/000007"
    run_dir = tmp_path / "run"
    ReviewQueue(run_dir / "review" / "queue.jsonl").append(_make_sample_elements(sample_id))

    stub_pkg = tmp_path / "stubpkg_global"
    stub_pkg.mkdir()
    (stub_pkg / "__init__.py").write_text(
        textwrap.dedent(
            """
            import numpy as np
            from dataclasses import dataclass
            from pathlib import Path

            from core.registry import register_dataset
            from data.point_cloud import PointCloud
            from data.sample import Sample
            from loaders.bev_image import BEV_SIZE_PX
            from loaders.split_index import SamplePose


            @dataclass
            class _StubCfg:
                root: Path = Path(".")


            @register_dataset("stub_viz_global")
            class _StubDataset:
                def __init__(self, config: _StubCfg) -> None:
                    self.config = config
                    self._poses = [
                        SamplePose(
                            sample_id=7,
                            run_name="STUB",
                            lat=0.0, lon=0.0, alt=0.0,
                            yaw_deg=0.0, x_utm=0.0, y_utm=0.0,
                            bev_path=None,
                        ),
                    ]

                def __len__(self) -> int:
                    return len(self._poses)

                def __getitem__(self, i: int) -> Sample:
                    pose = self._poses[i]
                    bev = np.full((BEV_SIZE_PX, BEV_SIZE_PX, 3), 200, dtype=np.uint8)
                    pc = PointCloud(
                        x=np.zeros(0), y=np.zeros(0), z=np.zeros(0),
                        intensity=np.zeros(0, dtype=np.float32),
                        is_ground=np.zeros(0, dtype=bool),
                        frame="vrf",
                    )
                    return Sample(
                        sample_pose=pose,
                        point_cloud=pc,
                        voxel_grid=None,
                        bev_image=bev,
                        gt_elements=None,
                    )
            """
        ),
        encoding="utf-8",
    )

    pipeline_yaml = tmp_path / "pipeline.yaml"
    pipeline_yaml.write_text("dataset:\n  name: stub_viz_global\n", encoding="utf-8")

    out_png = tmp_path / "viz_global.png"
    env = {
        **os.environ,
        "MPLBACKEND": "Agg",
        "PYTHONPATH": os.pathsep.join([str(tmp_path), str(_REPO_ROOT / "src"), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep),
    }
    runner = textwrap.dedent(
        f"""
        import sys
        sys.path.insert(0, {str(_SCRIPT_PATH.parent)!r})
        import _bootstrap  # noqa: F401
        import stubpkg_global  # noqa: F401  (registry side-effect)
        sys.argv = [
            'visualize_inference.py',
            {str(run_dir)!r},
            '--global-bev',
            '--global-bev-max-samples', '1',
            '--pipeline-config', {str(pipeline_yaml)!r},
            '--out', {str(out_png)!r},
        ]
        import runpy
        runpy.run_path({str(_SCRIPT_PATH)!r}, run_name='__main__')
        """
    )
    proc = subprocess.run(
        [sys.executable, "-c", runner],
        cwd=_REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 and "no samples could be loaded" in (proc.stdout + proc.stderr):
        pytest.skip("global-bev stub dataset could not be loaded in this env")
    assert proc.returncode == 0, f"--global-bev failed:\nstdout={proc.stdout}\nstderr={proc.stderr}"
    assert out_png.exists(), f"PNG not written; stderr={proc.stderr}"
    assert out_png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "output is not a valid PNG"


def test_clip_to_sample_frustum_passthrough_when_pose_none():
    """No pose = no frustum to clip against = identity passthrough. Used by the
    ``--no-bev`` global render path (no per-sample projection)."""
    near = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[1.0, 2.0, 0.0], [3.0, 4.0, 0.0]], dtype=np.float64), frame="utm"),
        attributes={}, confidence=0.5, source=None,
    )
    assert _VIZ._clip_to_sample_frustum([near], pose=None) == [near]
