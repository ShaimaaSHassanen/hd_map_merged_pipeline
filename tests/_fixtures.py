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


__all__ = ["empty_pc", "pose", "y_junction_sample"]
