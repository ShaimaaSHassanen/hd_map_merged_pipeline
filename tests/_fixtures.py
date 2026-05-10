"""Shared test scaffolding — small dataclass / Sample constructors used across test modules.

Imported via ``from _fixtures import ...`` (the repo's ``conftest.py`` adds ``tests/`` to
``sys.path``). Plain functions, not pytest fixtures — keeps existing tests' call style
(``empty_pc()`` rather than a ``def test_x(empty_pc):`` injection).

Add to this file when a helper is duplicated across ≥ 2 test modules. Don't pre-extract
single-use helpers — they're easier to read inline.
"""
from __future__ import annotations

import numpy as np

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.point_cloud import PointCloud
from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX
from loaders.split_index import SamplePose


def empty_pc() -> PointCloud:
    """Empty (zero-point) ``PointCloud`` in the vehicle reference frame.

    Use whenever a test needs a ``Sample`` but doesn't exercise the point-cloud branch —
    cheaper than constructing a synthetic cloud and avoids pulling in 3D-branch code paths.
    """
    return PointCloud(
        x=np.zeros(0),
        y=np.zeros(0),
        z=np.zeros(0),
        intensity=np.zeros(0, dtype=np.float32),
        is_ground=np.zeros(0, dtype=bool),
        frame="vrf",
    )


def pose(
    *,
    x_utm: float = 0.0,
    y_utm: float = 0.0,
    yaw_deg: float = 0.0,
    sample_id: int = 1,
    run_name: str = "T",
) -> SamplePose:
    """Minimal ``SamplePose``. All UTM coords / yaw default to zero.

    Keyword-only so callers can't accidentally supply positional args in a different order
    than the previous local ``_pose`` helpers (the old definitions drifted across files —
    some used ``x``/``y``, some ``x_utm``/``y_utm``).
    """
    return SamplePose(
        sample_id=sample_id,
        run_name=run_name,
        lat=0.0,
        lon=0.0,
        alt=0.0,
        yaw_deg=yaw_deg,
        x_utm=x_utm,
        y_utm=y_utm,
        bev_path=None,
    )


def y_junction_sample(*, full_bev: bool = False) -> Sample:
    """Sample with a Y-junction GT: one stem lane splits into two branches.

    Stem  : (-10, 0) → (0, 0)
    Left  : (0, 0)   → (10, 5)
    Right : (0, 0)   → (10, -5)

    ``full_bev=True`` returns a random-pixel ``(BEV_SIZE_PX, BEV_SIZE_PX, 3)`` BEV so the
    backbone has signal and layer-norm doesn't hit a zero-variance pathology. ``False``
    returns a tiny zero BEV (cheap; for tests that only inspect targets).
    """
    stem = MapElement(
        element_type=ElementType.LANE,
        geometry=Polyline3D(points=np.array([[-10.0, 0.0, 0.0], [0.0, 0.0, 0.0]], dtype=np.float64)),
        attributes={"source_id": 1},
    )
    left = MapElement(
        element_type=ElementType.LANE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [10.0, 5.0, 0.0]], dtype=np.float64)),
        attributes={"source_id": 2},
    )
    right = MapElement(
        element_type=ElementType.LANE,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [10.0, -5.0, 0.0]], dtype=np.float64)),
        attributes={"source_id": 3},
    )
    if full_bev:
        bev = np.random.default_rng(0).integers(0, 255, size=(BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    else:
        bev = np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=[stem, left, right],
    )


def make_stub_branch(
    *,
    name: str = "stub",
    modality: str = "ground",
    requires: list[str] | None = None,
):
    """Build a minimal stub ``Branch`` for trainer / dispatch tests.

    Branches are pure feature extractors after PR-5 — ``forward_features`` returns a
    placeholder tensor; ``forward_features_batch`` stacks per-sample. Heads (and the rest
    of the loss path) are exercised via ``make_stub_query_head`` and the trainer's
    ``top_level_components`` dict.

    Knobs (all optional):
    - ``name`` — registry-style branch name (default ``"stub"``).
    - ``modality`` — short alias used to key ``features_per_branch`` (default ``"ground"``
      so existing heads' ``attend_to=["ground"]`` matches without configuration).
    - ``requires`` — sets ``Branch.requires`` per-instance for
      ``test_branch_requires.py``-style tests.
    """
    import torch
    from torch import nn

    from branches.base import Branch

    class _StubBranch(Branch):
        pass

    _StubBranch.name = name
    _StubBranch.modality = modality
    if requires is not None:
        _StubBranch.requires = list(requires)

    def _init(self) -> None:
        nn.Module.__init__(self)
        self._param = nn.Parameter(torch.zeros(1))

    def _forward_features(self, sample):
        return torch.zeros(1, 1, 1, 1) + self._param

    def _forward_features_batch(self, samples):
        return torch.zeros(len(samples), 1, 1, 1) + self._param

    _StubBranch.__init__ = _init
    _StubBranch.forward_features = _forward_features
    _StubBranch.forward_features_batch = _forward_features_batch

    # ``ABCMeta`` computes ``__abstractmethods__`` at class-definition time. Methods we
    # bolt on post-hoc don't update that set, so the class stays uninstantiable. Clear it
    # explicitly — every abstract slot has a concrete override above.
    _StubBranch.__abstractmethods__ = frozenset()

    return _StubBranch()


def make_stub_query_head(
    *,
    name: str = "stub_head",
    loss_value: float = 0.0,
    predict_gt: bool = False,
    attend_to: list[str] | None = None,
    output_element_types: tuple[ElementType, ...] = (ElementType.CURB,),
    requires_branch_features: bool = True,
):
    """Build a minimal :class:`QueryHead` stub for trainer / runner tests.

    PR-5's feature-centric trainer dispatch reads heads off ``top_level_components["heads"]``
    and calls ``head.compute_loss(features_per_branch, samples)``. This factory produces a
    head that:

    - returns a constant ``loss_value`` from ``compute_loss`` (with ``requires_grad=True``
      via a tiny owned parameter, so backward works through it).
    - returns either an empty list or a perfect-prediction copy of ``sample.gt_elements``
      from ``forward_inference`` (toggle via ``predict_gt``).

    Used by trainer tests that need a non-zero loss key (``val_loss/stub_head``) or a
    perfect-prediction inference path for metric-aggregation testing.
    """
    import torch
    from torch import nn

    from branches.base import QueryHead

    class _StubQueryHead(QueryHead):
        pass

    _StubQueryHead.name = name
    _StubQueryHead.output_element_types = output_element_types
    _StubQueryHead.attend_to = list(attend_to) if attend_to is not None else ["ground"]
    _StubQueryHead.requires_branch_features = bool(requires_branch_features)

    def _init(self) -> None:
        nn.Module.__init__(self)
        self._param = nn.Parameter(torch.zeros(1))

    def _forward_inference(self, features_per_branch, sample):
        if predict_gt:
            return list(sample.gt_elements or [])
        return []

    def _compute_loss(self, features_per_branch, samples):
        return torch.zeros((), requires_grad=True) + self._param.sum() * 0.0 + loss_value

    _StubQueryHead.__init__ = _init
    _StubQueryHead.forward_inference = _forward_inference
    _StubQueryHead.compute_loss = _compute_loss
    _StubQueryHead.__abstractmethods__ = frozenset()

    return _StubQueryHead()


def make_query_decoder(*, d_model: int = 8, num_points: int = 8, hidden: int | None = None):
    """Tiny ``QueryGeometryDecoder`` instance for query-based head tests.

    Heads now receive their geometry decoder via constructor kwarg (separated from the
    head so fine-tuning a head's per-class classifier can't drag the decoder's weights).
    Test code that instantiates a head directly must also supply a decoder; this helper
    keeps the per-test boilerplate minimal.
    """
    from decoders._query_geometry import QueryGeometryDecoder

    return QueryGeometryDecoder(d_model=d_model, num_points=num_points, hidden=hidden)


__all__ = [
    "empty_pc",
    "make_query_decoder",
    "make_stub_branch",
    "make_stub_query_head",
    "pose",
    "y_junction_sample",
]
