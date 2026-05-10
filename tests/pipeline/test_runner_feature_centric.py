"""``PipelineRunner`` feature-centric dispatch path (PR-3c).

When constructed with a non-empty ``heads=`` list, the runner runs each branch's
``forward_features(sample)`` once per sample, builds a ``features_per_branch`` dict keyed by
``branch.modality``, then dispatches that dict to every top-level head's
``forward_inference``. Each emitted element gets ``SourceInfo.branch`` post-stamped to the
branch whose modality first appears in the head's ``attend_to`` list.

These tests pin the dispatch contract end-to-end with stub branches and stub heads — no
real backbone or backend involvement — so they stay deterministic and fast.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import Branch, QueryHead, resolve_owning_branch
from confidence.router import ConfidenceRouter  # noqa: F401  (import-side smoke)
from core.confidence import ThresholdConfig
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.sample import Sample
from export.lanelet2 import Lanelet2Exporter
from pipeline.runner import PipelineRunner, RunnerConfig


def _bare_sample() -> Sample:
    return Sample(
        sample_pose=pose(x_utm=564000.0, y_utm=5934000.0),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=None,
    )


class _StubDataset:
    """Minimal iterable dataset emitting ``n`` bare samples."""

    def __init__(self, n: int = 1) -> None:
        self.n = n

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, i: int) -> Sample:
        return _bare_sample()


class _SentinelGroundBranch(Branch):
    """Ground stub: ``forward_features`` returns a sentinel tensor; records call count."""

    name = "ground_2_5d"
    modality = "ground"

    def __init__(self) -> None:
        super().__init__()
        self._sentinel = torch.tensor([1.0, 2.0, 3.0])
        self.feature_calls = 0
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        self.feature_calls += 1
        return self._sentinel

    def compute_loss(self, sample: Sample):  # pragma: no cover
        return {}


class _SentinelAerialBranch(Branch):
    """Aerial stub keyed by ``modality='aerial'`` so the runner indexes it independently."""

    name = "aerial_3d"
    modality = "aerial"

    def __init__(self) -> None:
        super().__init__()
        self._sentinel = torch.tensor([10.0, 20.0])
        self.feature_calls = 0
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        self.feature_calls += 1
        return self._sentinel

    def compute_loss(self, sample: Sample):  # pragma: no cover
        return {}


class _RecordingHead(QueryHead):
    """Head that records the ``features_per_branch`` it received and emits one element.

    Emits ``SourceInfo(branch="", head=self.name, ...)`` so the runner's post-stamp gets
    a chance to fill the empty ``branch`` field.
    """

    output_element_types = (ElementType.CURB,)

    def __init__(self, name: str, attend_to: list[str]) -> None:
        super().__init__()
        self.name = name
        self.attend_to = attend_to
        self.received: list[dict] = []
        self._param = nn.Parameter(torch.zeros(1))

    def forward_inference(self, features_per_branch, sample: Sample) -> list[MapElement]:
        self.received.append(features_per_branch)
        return [
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                attributes={"head": self.name},
                source=SourceInfo(branch="", head=self.name, sample_id=sample.key),
            )
        ]

    def compute_loss(self, features_per_branch, sample):  # pragma: no cover
        raise NotImplementedError


class _PreStampedHead(QueryHead):
    """Head that emits an element with a head-set ``SourceInfo.branch`` — must NOT be overwritten."""

    name = "prestamped"
    output_element_types = (ElementType.CURB,)

    def __init__(self, attend_to: list[str]) -> None:
        super().__init__()
        self.attend_to = attend_to
        self._param = nn.Parameter(torch.zeros(1))

    def forward_inference(self, features_per_branch, sample: Sample) -> list[MapElement]:
        return [
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                attributes={},
                source=SourceInfo(branch="head-explicit", head=self.name, sample_id=sample.key),
            )
        ]

    def compute_loss(self, features_per_branch, sample):  # pragma: no cover
        raise NotImplementedError


def _runner(branches, heads, tmp_path: Path, *, skip: bool = False) -> PipelineRunner:
    config = RunnerConfig(
        dataset_name="stub",
        branch_names=[b.name for b in branches],
        exporter_names=["lanelet2"],
        thresholds=ThresholdConfig(default=0.0),  # routes everything to export
        out_dir=tmp_path,
        skip_branch_inference=skip,
    )
    return PipelineRunner(
        dataset=_StubDataset(n=1),
        branches=branches,
        exporters=[Lanelet2Exporter(source_crs="EPSG:32632")],
        config=config,
        heads=heads,
    )


def test_feature_centric_path_calls_forward_features_per_branch_and_dispatches_dict_to_heads(tmp_path: Path):
    """Each branch's ``forward_features`` is called once; heads receive a dict keyed by modality."""
    ground = _SentinelGroundBranch()
    aerial = _SentinelAerialBranch()
    head = _RecordingHead("recorder_ground", attend_to=["ground"])
    runner = _runner([ground, aerial], [head], tmp_path)

    runner.run()

    assert ground.feature_calls == 1
    assert aerial.feature_calls == 1
    assert len(head.received) == 1
    fpb = head.received[0]
    assert isinstance(fpb, dict)
    assert set(fpb.keys()) == {"ground", "aerial"}
    # Object identity: the dict points at exactly the tensors that ``forward_features`` produced.
    assert fpb["ground"] is ground._sentinel
    assert fpb["aerial"] is aerial._sentinel


def test_feature_centric_path_post_stamps_branch_from_attend_to(tmp_path: Path):
    """Head with ``attend_to=['ground']`` → emitted elements carry ``source.branch='ground_2_5d'``."""
    ground = _SentinelGroundBranch()
    aerial = _SentinelAerialBranch()
    head = _RecordingHead("recorder", attend_to=["ground"])
    runner = _runner([ground, aerial], [head], tmp_path)

    results = runner.run()

    elements = results[0].export_set
    assert len(elements) == 1
    assert elements[0].source.branch == "ground_2_5d"
    assert elements[0].source.head == "recorder"


def test_feature_centric_path_does_not_overwrite_explicit_branch_field(tmp_path: Path):
    """Heads that emit a non-empty ``source.branch`` keep their explicit value (fill-empty contract)."""
    ground = _SentinelGroundBranch()
    head = _PreStampedHead(attend_to=["ground"])
    runner = _runner([ground], [head], tmp_path)

    results = runner.run()

    elements = results[0].export_set
    assert len(elements) == 1
    assert elements[0].source.branch == "head-explicit"


def test_feature_centric_path_skips_branch_inference_flag(tmp_path: Path):
    """``skip_branch_inference=True`` → no ``forward_features`` calls, no head emissions."""
    ground = _SentinelGroundBranch()
    head = _RecordingHead("recorder", attend_to=["ground"])
    runner = _runner([ground], [head], tmp_path, skip=True)

    results = runner.run()

    assert ground.feature_calls == 0
    assert head.received == []  # head's forward_inference never invoked
    assert sum(len(r.export_set) for r in results) == 0


def test_feature_centric_path_handles_branch_forward_features_not_implemented(tmp_path: Path):
    """A branch raising ``NotImplementedError`` from ``forward_features`` is skipped, not fatal.

    The remaining branches still run and heads attending to other modalities still fire.
    """

    class _NyiAerial(Branch):
        name = "aerial_3d"
        modality = "aerial"

        def __init__(self) -> None:
            super().__init__()
            self._param = nn.Parameter(torch.zeros(1))

        def forward_features(self, sample: Sample) -> torch.Tensor:
            raise NotImplementedError("aerial NYI")

        def compute_loss(self, sample):  # pragma: no cover
            return {}

    ground = _SentinelGroundBranch()
    aerial = _NyiAerial()
    head = _RecordingHead("recorder", attend_to=["ground"])
    runner = _runner([ground, aerial], [head], tmp_path)

    runner.run()

    fpb = head.received[0]
    assert "ground" in fpb
    assert "aerial" not in fpb  # NYI branch contributed nothing


def test_feature_centric_path_skips_head_when_attend_to_modality_unavailable(tmp_path: Path):
    """Head with ``attend_to=['aerial']`` but no aerial branch in the runner is skipped.

    Modality-dropout dispatch: a head is silently skipped when none of its declared
    ``attend_to`` modalities are present in ``features_per_branch``. No element is emitted.
    The head's ``forward_inference`` is never called.
    """
    ground = _SentinelGroundBranch()
    head = _RecordingHead("aerial_only_head", attend_to=["aerial"])
    runner = _runner([ground], [head], tmp_path)

    results = runner.run()

    assert results[0].export_set == []
    assert head.received == [], "head's forward_inference should not have been invoked"


def test_feature_centric_head_inference_keyerror_is_swallowed(tmp_path: Path):
    """A head whose ``forward_inference`` raises ``KeyError`` (e.g. indexes a missing modality)
    causes the runner to log + yield ``[]`` for that head — other heads still run.

    Pins the ``except (NotImplementedError, KeyError):`` guard in ``_dispatch_feature_centric``.
    """

    class _AerialIndexingHead(QueryHead):
        name = "aerial_indexer"
        output_element_types = (ElementType.CURB,)

        def __init__(self) -> None:
            super().__init__()
            self.attend_to = ["aerial"]
            self._param = nn.Parameter(torch.zeros(1))

        def forward_inference(self, features_per_branch, sample):
            # Will raise: 'aerial' isn't in features_per_branch (no aerial branch).
            _ = features_per_branch["aerial"]
            return []

        def compute_loss(self, features_per_branch, sample):  # pragma: no cover
            raise NotImplementedError

    ground = _SentinelGroundBranch()
    raising = _AerialIndexingHead()
    surviving = _RecordingHead("survivor", attend_to=["ground"])
    runner = _runner([ground], [raising, surviving], tmp_path)

    results = runner.run()

    # Surviving head's element still made it through.
    assert len(surviving.received) == 1
    assert sum(len(r.export_set) for r in results) == 1


def test_resolve_owning_branch_picks_first_attend_to_modality():
    """``resolve_owning_branch(head, branches)`` matches ``head.attend_to[0]`` against ``branch.modality``.

    Phase 1 (single-modality) returns the first matching branch; the order of
    ``head.attend_to`` is the tiebreak. Pinned at the helper level (the runner uses it
    directly inside ``_dispatch_feature_centric`` to decide both bucketing and post-stamp).
    """
    ground = _SentinelGroundBranch()
    aerial = _SentinelAerialBranch()
    branches_list = [ground, aerial]

    head_g = _RecordingHead("g", attend_to=["ground"])
    head_a = _RecordingHead("a", attend_to=["aerial"])
    head_first_wins = _RecordingHead("fw", attend_to=["ground", "aerial"])

    assert resolve_owning_branch(head_g, branches_list) is ground
    assert resolve_owning_branch(head_a, branches_list) is aerial
    # First match in attend_to wins, regardless of branch list order.
    assert resolve_owning_branch(head_first_wins, branches_list) is ground


def test_resolve_owning_branch_returns_none_when_no_branch_matches():
    """Head with ``attend_to=['camera']`` against [ground, aerial] → None.

    The runner uses the ``None`` return as a sentinel: the post-stamp helper is a no-op
    when the owning branch can't be resolved (``stamp_source_branch_if_unset(elements, None)``).
    """
    ground = _SentinelGroundBranch()
    aerial = _SentinelAerialBranch()
    head_unknown = _RecordingHead("u", attend_to=["camera"])

    assert resolve_owning_branch(head_unknown, [ground, aerial]) is None


def test_resolve_owning_branch_returns_none_when_aerial_modality_missing_from_branches():
    """Head with ``attend_to=['aerial']`` but only a ground branch in the runner → ``None``."""
    ground = _SentinelGroundBranch()
    head_a = _RecordingHead("a", attend_to=["aerial"])

    assert resolve_owning_branch(head_a, [ground]) is None


class _SelfContainedHead(QueryHead):
    """Head with ``requires_branch_features=False`` — owns its own encoder.

    Records what ``features_per_branch`` it received and emits one element. Used to pin
    the runner's branch-skip path: when only self-contained heads are enabled, the
    runner must not call any branch's ``forward_features``.
    """

    output_element_types = (ElementType.CURB,)
    requires_branch_features = False

    def __init__(self, name: str, attend_to: list[str]) -> None:
        super().__init__()
        self.name = name
        self.attend_to = attend_to
        self.received: list[dict] = []
        self._param = nn.Parameter(torch.zeros(1))

    def forward_inference(self, features_per_branch, sample: Sample) -> list[MapElement]:
        self.received.append(features_per_branch)
        return [
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                attributes={"head": self.name},
                source=SourceInfo(branch="", head=self.name, sample_id=sample.key),
            )
        ]

    def compute_loss(self, features_per_branch, sample):  # pragma: no cover
        raise NotImplementedError


def test_feature_centric_path_skips_branch_forward_when_only_self_contained_heads(tmp_path: Path):
    """Pin the runner-side speed lever: when every enabled head has
    ``requires_branch_features=False``, the runner must not invoke any branch's
    ``forward_features``. Mirrors the trainer's skip path.

    The self-contained head is still dispatched and its emitted elements still get the
    owning-branch post-stamp so downstream fusion / dedup keeps working.
    """
    ground = _SentinelGroundBranch()
    self_contained = _SelfContainedHead(name="self_contained", attend_to=["ground"])
    runner = _runner([ground], [self_contained], tmp_path)

    results = runner.run()

    assert ground.feature_calls == 0, "branch.forward_features must not run when no head needs features"
    assert len(self_contained.received) == 1, "self-contained head must still be dispatched"
    elements = results[0].export_set
    assert len(elements) == 1
    assert elements[0].source.branch == "ground_2_5d", "post-stamp must still fire"


def test_feature_centric_path_self_contained_head_receives_empty_features_dict(tmp_path: Path):
    """The self-contained head sees ``features_per_branch={}`` — pin the contract so head
    implementations can rely on it (and so no other branch's tensor accidentally leaks in).
    """
    ground = _SentinelGroundBranch()
    self_contained = _SelfContainedHead(name="self_contained", attend_to=["ground"])
    runner = _runner([ground], [self_contained], tmp_path)

    runner.run()

    assert self_contained.received == [{}]


def test_feature_centric_path_runs_branch_when_any_head_requires_features(tmp_path: Path):
    """Mixed: one self-contained + one feature-consuming head → branch runs once.

    The skip is all-or-nothing: a single feature-consuming head keeps the backbone alive
    for everyone. Both heads are dispatched.
    """
    ground = _SentinelGroundBranch()
    self_contained = _SelfContainedHead(name="self_contained", attend_to=["ground"])
    feature_consuming = _RecordingHead("needs_feats", attend_to=["ground"])
    runner = _runner([ground], [self_contained, feature_consuming], tmp_path)

    runner.run()

    assert ground.feature_calls == 1
    assert len(self_contained.received) == 1
    assert len(feature_consuming.received) == 1
    # The feature-consuming head sees the ground tensor; the self-contained one sees the
    # same dict (the runner builds one features_per_branch per sample and shares it
    # across heads — pin that the dict has the expected key shape for both).
    assert set(feature_consuming.received[0].keys()) == {"ground"}


def test_legacy_fallback_path_when_no_heads_provided(tmp_path: Path):
    """``heads=None`` (or empty) → runner uses ``branch.forward(sample)``, NOT ``forward_features``.

    Pins the back-compat contract: a stub branch that overrides ``forward()`` directly (no
    ``forward_features`` implementation) keeps working when the runner is built without a
    top-level heads list. Mirrors the existing ``_IdentityBranch`` smoke test but makes the
    contract explicit.
    """

    class _LegacyBranch:
        """Test stub that ONLY exposes ``forward(sample)`` — no ``forward_features``."""

        name = "legacy"
        modality = "legacy"

        def __init__(self) -> None:
            self.forward_calls = 0

        def forward(self, sample: Sample) -> list[MapElement]:
            self.forward_calls += 1
            return [
                MapElement(
                    element_type=ElementType.CURB,
                    geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                    attributes={"label": "legacy"},
                    confidence=1.0,
                )
            ]

    branch = _LegacyBranch()
    config = RunnerConfig(
        dataset_name="stub",
        branch_names=["legacy"],
        exporter_names=["lanelet2"],
        thresholds=ThresholdConfig(default=0.0),
        out_dir=tmp_path,
    )
    runner = PipelineRunner(
        dataset=_StubDataset(n=2),
        branches=[branch],
        exporters=[Lanelet2Exporter(source_crs="EPSG:32632")],
        config=config,
        # No heads= argument → fallback path.
    )

    results = runner.run()
    assert branch.forward_calls == 2
    # Two samples, one element each → two elements routed to export.
    assert sum(len(r.export_set) for r in results) == 2


__all__: list[str] = []
