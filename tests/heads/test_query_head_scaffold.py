"""Stage-1 refactor regression pins for ``heads._bev_bases._QueryHeadScaffold``.

PR-6 Stage 1 consolidated ``compute_loss`` and ``forward_inference`` onto the shared
scaffold. These tests pin (a) the template path produces a finite scalar loss in both
modes and (b) inference emits the right :class:`MapElement` geometry subclass — so a
future refactor can't accidentally swap polyline / polygon classes.
"""
from __future__ import annotations

import numpy as np
import torch

from _fixtures import empty_pc, make_query_decoder, pose
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from data.sample import Sample
from heads._bev_bases import (
    BEVPolygonWithClassesQueryHead,
    BEVPolylineQueryHead,
    BEVPolylineWithClassesQueryHead,
)


def _polyline_decoder():
    return make_query_decoder(d_model=8, num_points=8)


def _polygon_decoder():
    return make_query_decoder(d_model=8, num_points=8)


class _PolylineNoClasses(BEVPolylineQueryHead):
    name = "scaffold_polyline_no_classes"
    output_element_types = (ElementType.CURB,)
    element_type = ElementType.CURB


class _PolylineWithClasses(BEVPolylineWithClassesQueryHead):
    name = "scaffold_polyline_with_classes"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    default_classes = ["solid"]


class _PolygonWithClasses(BEVPolygonWithClassesQueryHead):
    name = "scaffold_polygon_with_classes"
    output_element_types = (ElementType.MARKING_POLYGON,)
    element_type = ElementType.MARKING_POLYGON
    default_classes = ["pedestrian_crossing"]


def _features() -> torch.Tensor:
    torch.manual_seed(0)
    return torch.randn(1, 8, 4, 4)


def _sample_with_gt() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]])),
            ),
            MapElement(
                element_type=ElementType.MARKING_LINE,
                geometry=Polyline3D(points=np.array([[0.0, 1.0, 0.0], [3.0, 1.0, 0.0]])),
                attributes={"kind": "solid"},
            ),
            MapElement(
                element_type=ElementType.MARKING_POLYGON,
                geometry=Polygon3D(points=np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)),
                attributes={"kind": "pedestrian_crossing"},
            ),
        ],
    )


def _saturate_presence(head) -> None:
    """Saturate the presence head so every query fires above ``presence_threshold``."""
    with torch.no_grad():
        head.decoder.presence_head.weight.zero_()
        head.decoder.presence_head.bias.fill_(10.0)


def test_compute_loss_template_handles_with_classes_and_without():
    """Same scaffold path returns a finite scalar in both head variants."""
    sample = _sample_with_gt()
    features = _features()
    for head in (
        _PolylineNoClasses(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2),
        _PolylineWithClasses(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2),
    ):
        head.train()
        loss = head.compute_loss({"ground": features}, [sample])
        assert torch.is_tensor(loss) and loss.shape == ()
        assert torch.isfinite(loss) and loss.requires_grad


def test_forward_inference_template_picks_correct_geometry_class():
    """Polyline heads emit ``Polyline3D``; polygon heads emit ``Polygon3D``."""
    features = _features()
    bare = Sample(sample_pose=pose(), point_cloud=empty_pc(), voxel_grid=None,
                  bev_image=np.zeros((16, 16, 3), dtype=np.uint8), gt_elements=None)
    polyline = _PolylineNoClasses(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    polygon = _PolygonWithClasses(decoder=_polygon_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    for head, expected in [(polyline, Polyline3D), (polygon, Polygon3D)]:
        _saturate_presence(head)
        head.eval()
        with torch.no_grad():
            elements = head.forward_inference({"ground": features}, bare)
        assert len(elements) > 0
        assert head.geometry_cls is expected
        for el in elements:
            assert isinstance(el.geometry, expected)
