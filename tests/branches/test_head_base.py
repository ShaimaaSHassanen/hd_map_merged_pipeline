"""GroundHead.bev_pixel_to_utm round-trip + elements_from_mask MVP behaviour."""
import numpy as np

from _fixtures import empty_pc, pose
from branches.ground.heads.base import GroundHead, elements_from_mask
from branches.ground.targets import utm_to_bev_pixels
from core.element import SourceInfo
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.sample import Sample
from loaders.bev_image import BEV_RESOLUTION_M, BEV_SIZE_PX


def test_bev_pixel_to_utm_inverse_of_utm_to_bev_pixels():
    """For several UTM points, going UTM → pixel → UTM round-trips within one pixel of resolution."""
    sample_pose = pose(x_utm=1234.0, y_utm=5678.0, yaw_deg=30.0)
    # Pick UTM points that lie comfortably inside the BEV footprint.
    utm_points = np.array(
        [
            [sample_pose.x_utm + 0.0, sample_pose.y_utm + 0.0],
            [sample_pose.x_utm + 5.0, sample_pose.y_utm - 3.0],
            [sample_pose.x_utm - 7.0, sample_pose.y_utm + 2.0],
            [sample_pose.x_utm + 12.0, sample_pose.y_utm + 8.0],
        ],
        dtype=np.float64,
    )
    pixels = utm_to_bev_pixels(utm_points, sample_pose.x_utm, sample_pose.y_utm, sample_pose.yaw_deg)

    # Every pixel must be in-bounds for this test to be meaningful.
    assert np.all((pixels >= 0) & (pixels < BEV_SIZE_PX))

    # Pixel rounding is up to ±1 pixel (= 1 * BEV_RESOLUTION_M = 5 cm) per axis. Allow 2 px.
    tol_m = 2 * BEV_RESOLUTION_M
    for (utm_x, utm_y), (row, col) in zip(utm_points, pixels):
        round_x, round_y = GroundHead.bev_pixel_to_utm((int(row), int(col)), sample_pose)
        assert abs(round_x - utm_x) <= tol_m, f"x off by {round_x - utm_x}"
        assert abs(round_y - utm_y) <= tol_m, f"y off by {round_y - utm_y}"


def _synthetic_sample(image_size: int = 64) -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((image_size, image_size, 3), dtype=np.uint8),
        gt_elements=None,
    )


def test_elements_from_mask_horizontal_stripe_emits_polyline():
    """A wide horizontal stripe in the prob mask becomes one MapElement polyline."""
    h = w = 64
    prob = np.zeros((h, w), dtype=np.float32)
    # Stripe across rows 28..32, all columns → wider than tall → bbox horizontal direction.
    prob[28:33, :] = 0.9

    sample = _synthetic_sample(image_size=h)
    source = SourceInfo(branch="ground_2_5d", head="curbs", sample_id=sample.key)
    elements = elements_from_mask(
        prob_mask=prob,
        sample=sample,
        element_type=ElementType.CURB,
        source=source,
        threshold=0.5,
        min_pixels=10,
    )

    assert len(elements) >= 1
    el = elements[0]
    assert el.element_type is ElementType.CURB
    assert isinstance(el.geometry, Polyline3D)
    assert el.geometry.points.shape == (2, 3)
    assert el.geometry.frame == "utm"
    assert el.source is source


def test_elements_from_mask_kind_attribute_attached_when_supplied():
    """Passing ``extra_attributes={'kind': 'solid'}`` propagates to the emitted MapElement."""
    h = w = 32
    prob = np.zeros((h, w), dtype=np.float32)
    prob[10:14, 4:28] = 0.99
    sample = _synthetic_sample(image_size=h)

    elements = elements_from_mask(
        prob_mask=prob,
        sample=sample,
        element_type=ElementType.MARKING_LINE,
        source=SourceInfo(branch="ground_2_5d", head="marking_line_classifier", sample_id=sample.key),
        extra_attributes={"kind": "solid"},
        threshold=0.5,
        min_pixels=10,
    )
    assert len(elements) >= 1
    assert elements[0].attributes.get("kind") == "solid"


def test_elements_from_mask_below_threshold_is_empty():
    """An entirely below-threshold mask yields no elements."""
    h = w = 16
    prob = np.full((h, w), 0.1, dtype=np.float32)
    sample = _synthetic_sample(image_size=h)

    elements = elements_from_mask(
        prob_mask=prob,
        sample=sample,
        element_type=ElementType.CURB,
        source=SourceInfo(branch="ground_2_5d", head="curbs", sample_id=sample.key),
        threshold=0.5,
        min_pixels=4,
    )
    assert elements == []
