"""Target rasterization for the ground branch."""
import numpy as np

from branches.ground.targets import (
    rasterize_polyline,
    rasterize_polygon,
    utm_to_bev_pixels,
    build_targets,
)
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polyline3D, Polygon3D
from data.point_cloud import PointCloud
from data.sample import Sample
from loaders.bev_image import BEV_HALF_EXTENT_M, BEV_SIZE_PX
from loaders.split_index import SamplePose


def _empty_pc() -> PointCloud:
    return PointCloud(
        x=np.zeros(0), y=np.zeros(0), z=np.zeros(0),
        intensity=np.zeros(0, dtype=np.float32), is_ground=np.zeros(0, dtype=bool),
        frame="vrf",
    )


def _pose(x: float = 0.0, y: float = 0.0, yaw_deg: float = 0.0) -> SamplePose:
    return SamplePose(
        sample_id=1, run_name="T", lat=0.0, lon=0.0, alt=0.0, yaw_deg=yaw_deg,
        x_utm=x, y_utm=y, bev_path=None,
    )


def test_utm_to_bev_pixels_at_pose_is_image_center():
    """A point at the pose origin maps to the BEV image center."""
    pix = utm_to_bev_pixels(np.array([[0.0, 0.0]]), pose_x=0.0, pose_y=0.0, yaw_deg=0.0)
    expected = BEV_SIZE_PX // 2
    # Half-extent is exclusive of the +half boundary; allow ±1 pixel.
    assert abs(int(pix[0, 0]) - expected) <= 1
    assert abs(int(pix[0, 1]) - expected) <= 1


def test_utm_to_bev_pixels_forward_is_image_up():
    """A point 5 m forward of the pose (yaw=0 means +x is east) ends up above the image center."""
    pix = utm_to_bev_pixels(np.array([[5.0, 0.0]]), pose_x=0.0, pose_y=0.0, yaw_deg=0.0)
    # +x in UTM, with yaw=0 (no rotation), → +x in VRF (forward) → image-up (smaller row).
    assert int(pix[0, 0]) < BEV_SIZE_PX // 2


def test_rasterize_polyline_through_center():
    polyline = Polyline3D(points=np.array([[-5.0, 0.0, 0.0], [5.0, 0.0, 0.0]], dtype=np.float64))
    mask = rasterize_polyline(polyline, pose_x=0.0, pose_y=0.0, yaw_deg=0.0, line_width_px=2)
    assert mask.shape == (BEV_SIZE_PX, BEV_SIZE_PX)
    assert mask.dtype == np.uint8
    # The polyline passes through the image center column → that column should have positives.
    center_col = BEV_SIZE_PX // 2
    assert mask[:, center_col].sum() > 0


def test_rasterize_polygon_fills_interior():
    # 4×4 m square centered at the pose
    polygon = Polygon3D(
        points=np.array(
            [[-2.0, -2.0, 0.0], [2.0, -2.0, 0.0], [2.0, 2.0, 0.0], [-2.0, 2.0, 0.0]],
            dtype=np.float64,
        )
    )
    mask = rasterize_polygon(polygon, pose_x=0.0, pose_y=0.0, yaw_deg=0.0)
    # 4×4 m at 0.05 m/px ≈ 80×80 px. Allow ±5 px tolerance per side.
    expected_pixels = 80 * 80
    actual = int(mask.sum())
    assert abs(actual - expected_pixels) < expected_pixels * 0.2, f"got {actual}, expected ~{expected_pixels}"


def test_build_targets_routes_kind_to_class_mask():
    """A MARKING_LINE element with kind=solid populates the marking_line + solid masks but not dashed."""
    pose = _pose(x=0.0, y=0.0, yaw_deg=0.0)
    el = MapElement(
        element_type=ElementType.MARKING_LINE,
        geometry=Polyline3D(points=np.array([[-3.0, 1.0, 0.0], [3.0, 1.0, 0.0]], dtype=np.float64)),
        attributes={"kind": "solid"},
    )
    sample = Sample(
        sample_pose=pose,
        point_cloud=_empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8),
        gt_elements=[el],
    )
    targets = build_targets(
        sample,
        marking_line_classes=["solid", "dashed", "stop_line"],
        marking_polygon_classes=["pedestrian_crossing", "chevron"],
    )
    assert targets["marking_line"].sum() > 0
    assert targets["marking_line_classes"]["solid"].sum() > 0
    assert targets["marking_line_classes"]["dashed"].sum() == 0
    assert targets["marking_line_classes"]["stop_line"].sum() == 0
    assert targets["curbs"].sum() == 0
    assert targets["marking_polygon"].sum() == 0
