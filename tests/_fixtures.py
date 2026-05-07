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
    requires: list[str] | None = None,
    head_name: str | None = "stub_head",
    head_module: "torch.nn.Module | None" = None,
    forward_override=None,
    compute_loss_batch_value: float | None = None,
):
    """Build a minimal stub ``Branch`` for trainer / dispatch tests.

    Replaces the 5+ near-identical ``_StubBranch`` definitions across
    ``tests/training/test_trainer_*.py`` and ``tests/branches/test_branch_requires.py``.

    Knobs (all optional):
    - ``name`` — registry-style branch name (default ``"stub"``).
    - ``requires`` — sets ``Branch.requires`` per-instance for
      ``test_branch_requires.py``-style tests.
    - ``head_name`` — register a single head into ``branch.heads`` under this key. Pass
      ``None`` to skip (zero-head branch).
    - ``head_module`` — the actual head module. Defaults to ``nn.Linear(1, 1)`` if a
      ``head_name`` is given. Use ``nn.Parameter(torch.zeros(1))`` style if a particular
      test wants minimal params.
    - ``forward_override`` — callable ``(self, sample) -> list[MapElement]``. Replaces the
      default ``forward`` (which returns ``[]``) — used by tests that need a "perfect
      detector" stub returning ``sample.gt_elements``.
    - ``compute_loss_batch_value`` — when set, ``compute_loss_batch`` returns
      ``{head_name: torch.zeros(()) + value}`` (constant scalar). Used by validate-tests
      that need a non-degenerate loss path.
    """
    import torch
    from torch import nn

    from branches.base import Branch

    class _StubBranch(Branch):
        pass

    _StubBranch.name = name
    if requires is not None:
        _StubBranch.requires = list(requires)

    def _init(self) -> None:
        Branch.__init__(self)
        self._param = nn.Parameter(torch.zeros(1))
        if head_name is not None:
            self.heads[head_name] = head_module if head_module is not None else nn.Linear(1, 1)

    def _forward_features(self, sample):
        return torch.zeros(1)

    def _compute_loss(self, sample):
        return {}

    def _compute_loss_batch(self, samples):
        v = compute_loss_batch_value or 0.0
        return {head_name or "loss": torch.zeros((), requires_grad=True) + v}

    _StubBranch.__init__ = _init
    _StubBranch.forward_features = _forward_features
    _StubBranch.compute_loss = _compute_loss
    if forward_override is not None:
        _StubBranch.forward = forward_override
    if compute_loss_batch_value is not None or head_name is not None:
        _StubBranch.compute_loss_batch = _compute_loss_batch

    # ``ABCMeta`` computes ``__abstractmethods__`` at class-definition time. Methods we
    # bolt on post-hoc don't update that set, so the class stays uninstantiable. Clear it
    # explicitly — every abstract slot has a concrete override above.
    _StubBranch.__abstractmethods__ = frozenset()

    return _StubBranch()


__all__ = ["empty_pc", "make_stub_branch", "pose", "y_junction_sample"]
