"""Direct unit tests for ``branches.ground.targets``.

Pins the per-element resampling behaviour + the per-sample target builder. Heads'
``compute_loss`` tests cover this indirectly; these tests pin endpoints / closure /
class-dict contracts directly.
"""
from __future__ import annotations

import numpy as np

from _fixtures import empty_pc, pose
from branches.ground.targets import (
    extract_polygon_targets,
    extract_polyline_targets,
    resample_polygon,
    resample_polyline,
)
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from data.sample import Sample


def _sample(elements: list[MapElement]) -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=elements,
    )


def _polyline(pts):
    return Polyline3D(points=np.asarray(pts, dtype=np.float64))


def _polygon(pts):
    return Polygon3D(points=np.asarray(pts, dtype=np.float64))


def test_resample_polyline_preserves_endpoints_and_uniform_spacing():
    """Endpoints stay; intermediate points sit at uniform arc-length intervals."""
    pts = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]])
    out = resample_polyline(pts, num_points=5)
    assert out.shape == (5, 3)
    assert np.allclose(out[0], pts[0]) and np.allclose(out[-1], pts[1])
    diffs = np.linalg.norm(np.diff(out, axis=0), axis=1)
    assert np.allclose(diffs, diffs.mean(), atol=1e-9)


def test_resample_polygon_uniform_perimeter():
    """Polygon resamples to ``num_points`` evenly around the closed perimeter."""
    pts = np.array([[0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [4.0, 4.0, 0.0], [0.0, 4.0, 0.0]])
    out = resample_polygon(pts, num_points=8)
    closed = np.vstack([out, out[:1]])
    diffs = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    assert out.shape == (8, 3)
    assert np.allclose(diffs, diffs.mean(), atol=1e-9)


def test_extract_polyline_targets_drops_out_of_crop_elements():
    """Element entirely outside the BEV crop extent (~25.6 m half-extent) is dropped."""
    near = MapElement(element_type=ElementType.CURB, geometry=_polyline([[0, 0, 0], [3, 0, 0]]))
    far = MapElement(element_type=ElementType.CURB, geometry=_polyline([[1000, 1000, 0], [1010, 1000, 0]]))
    targets = extract_polyline_targets(_sample([near, far]), element_type=ElementType.CURB, num_points=4)
    assert targets.geometry.shape == (1, 4, 3)


def test_empty_result_yields_zero_shape_geometry():
    """No matching in-crop elements → ``geometry.shape == (0, K, 3)`` + empty ``classes``."""
    targets = extract_polyline_targets(_sample([]), element_type=ElementType.CURB, num_points=6)
    assert targets.geometry.shape == (0, 6, 3)
    assert targets.classes == []


def test_class_dict_marks_matched_kind_only():
    """``classes`` dict has ``1.0`` for the GT element's ``kind`` and ``0.0`` elsewhere."""
    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=_polyline([[0, 0, 0], [3, 0, 0]]),
        attributes={"kind": "solid"},
    )
    targets = extract_polyline_targets(
        _sample([el]), element_type=ElementType.MARKING_LINE, num_points=4,
        classes=["solid", "dashed", "stop_line"],
    )
    assert targets.classes == [{"solid": 1.0, "dashed": 0.0, "stop_line": 0.0}]


def test_extract_polygon_targets_basic():
    """Polygon extractor emits ``(M, K, 3)`` geometry + matching class dicts."""
    el = MapElement(
        element_type=ElementType.MARKING_POLYGON,
        geometry=_polygon([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0]]),
        attributes={"kind": "pedestrian_crossing"},
    )
    targets = extract_polygon_targets(_sample([el]), num_points=8, classes=["pedestrian_crossing", "chevron"])
    assert targets.geometry.shape == (1, 8, 3)
    assert targets.classes[0] == {"pedestrian_crossing": 1.0, "chevron": 0.0}
