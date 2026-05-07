"""Direct-instantiation tests for the reusable query-based BEV head bases.

The three bases:

- :class:`BEVPolylineQueryHead` — single-class polyline detection (curbs, lanes).
- :class:`BEVPolylineWithClassesQueryHead` — polyline detection + per-class binary
  classifiers (marking lines).
- :class:`BEVPolygonWithClassesQueryHead` — polygon detection + per-class classifiers
  (marking polygons).

Each pin verifies the dispatch contract (queries → cross-attention → decoder) on a tiny
synthetic feature map without involving a real backbone or registered head. ``d_model``
and ``num_points`` come from the supplied decoder (single source of truth).
"""
from __future__ import annotations

import numpy as np
import pytest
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


def _polyline_decoder(num_points: int = 8, d_model: int = 8):
    return make_query_decoder(d_model=d_model, num_points=num_points)


def _polygon_decoder(num_points: int = 8, d_model: int = 8):
    return make_query_decoder(d_model=d_model, num_points=num_points)


class _CurbLikeHead(BEVPolylineQueryHead):
    name = "test_curb"
    output_element_types = (ElementType.CURB,)
    element_type = ElementType.CURB


class _LineLikeHead(BEVPolylineWithClassesQueryHead):
    name = "test_line"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    default_classes = ["solid", "dashed"]


class _PolyLikeHead(BEVPolygonWithClassesQueryHead):
    name = "test_poly"
    output_element_types = (ElementType.MARKING_POLYGON,)
    element_type = ElementType.MARKING_POLYGON
    default_classes = ["pedestrian_crossing"]


def _gt_sample() -> Sample:
    """Sample with one in-crop curb, line, and polygon — enough for the per-head loss path."""
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={},
            ),
            MapElement(
                element_type=ElementType.MARKING_LINE,
                geometry=Polyline3D(points=np.array([[0.0, 1.0, 0.0], [3.0, 1.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "solid"},
            ),
            MapElement(
                element_type=ElementType.MARKING_POLYGON,
                geometry=Polygon3D(
                    points=np.array(
                        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]],
                        dtype=np.float64,
                    )
                ),
                attributes={"kind": "pedestrian_crossing"},
            ),
        ],
    )


def _bare_sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((16, 16, 3), dtype=np.uint8),
        gt_elements=None,
    )


def _features(in_channels: int = 8, size: int = 4) -> torch.Tensor:
    """Tiny ``(1, C, size, size)`` feature map. Small enough for the test to run quickly."""
    torch.manual_seed(0)
    return torch.randn(1, in_channels, size, size)


def test_polyline_head_attend_to_defaults_to_ground():
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    assert head.attend_to == ["ground"]


def test_polyline_head_holds_learnable_queries_with_correct_shape():
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=7, num_attn_heads=2)
    assert head.queries.shape == (7, 8)
    assert head.queries.requires_grad


def test_polyline_head_attend_returns_query_token_shape():
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    features = _features(in_channels=8)
    with torch.no_grad():
        tokens = head._attend({"ground": features})
    assert tokens.shape == (1, 4, 8)


def test_polyline_head_compute_loss_returns_finite_scalar_with_grad():
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.train()
    sample = _gt_sample()
    features = _features(in_channels=8)
    loss = head.compute_loss({"ground": features}, [sample])
    assert torch.is_tensor(loss)
    assert loss.shape == ()
    assert torch.isfinite(loss)
    assert loss.requires_grad


def test_polyline_head_forward_inference_returns_list_of_map_elements():
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    sample = _bare_sample()
    features = _features(in_channels=8)
    with torch.no_grad():
        elements = head.forward_inference({"ground": features}, sample)
    assert isinstance(elements, list)
    for el in elements:
        assert isinstance(el, MapElement)
        assert el.element_type is ElementType.CURB
        assert el.source.branch == ""
        assert el.source.head == "test_curb"


def test_polyline_with_classes_head_classifier_emits_per_class_logits():
    """Per-class classifier (head-local now) emits one logit per class per query."""
    head = _LineLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    features = _features(in_channels=8)
    with torch.no_grad():
        queries = head._attend({"ground": features})
        class_logits = head.classifier(queries)
    assert set(class_logits.keys()) == {"solid", "dashed"}
    for logits in class_logits.values():
        assert logits.shape == (1, 4)


def test_polyline_with_classes_head_compute_loss_uses_classification_term():
    head = _LineLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.train()
    sample = _gt_sample()
    features = _features(in_channels=8)
    loss = head.compute_loss({"ground": features}, [sample])
    assert torch.isfinite(loss)
    assert loss.requires_grad


def test_polygon_with_classes_head_compute_loss_returns_finite_scalar():
    head = _PolyLikeHead(decoder=_polygon_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.train()
    sample = _gt_sample()
    features = _features(in_channels=8)
    loss = head.compute_loss({"ground": features}, [sample])
    assert torch.isfinite(loss)
    assert loss.requires_grad


def test_compute_loss_raises_when_sample_lacks_gt():
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    sample = _bare_sample()
    features = _features(in_channels=8)
    with pytest.raises(ValueError):
        head.compute_loss({"ground": features}, [sample])


def test_compute_loss_raises_on_empty_samples_list():
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    features = _features(in_channels=8)
    with pytest.raises(ValueError, match="non-empty samples list"):
        head.compute_loss({"ground": features}, [])


def test_freeze_all_except_class_only_updates_one_class():
    head = _LineLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.freeze_all_except_class("solid")
    for cls_name, sub in head.classifier._heads.items():
        for p in sub.parameters():
            assert p.requires_grad == (cls_name == "solid")


def test_decoder_is_not_a_submodule_of_head():
    """Head holds a non-submodule reference to the decoder so its parameters don't appear
    in the head's state_dict — the decoder checkpoints separately under ``decoders/``.
    """
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    state_keys = list(head.state_dict().keys())
    assert not any(k.startswith("_decoder") or k.startswith("decoder.") for k in state_keys), (
        f"decoder weights leaked into head state_dict: {state_keys}"
    )


def test_attend_raises_when_no_attended_modality_available():
    """Head with ``attend_to=["ground"]`` given a features dict without ``ground`` raises.

    This is the safety net — the trainer / runner pre-checks ``attended_modalities`` and
    silently skips the head; this raise catches the case where someone bypasses the
    dispatcher and calls ``_attend`` directly with a mismatched features dict.
    """
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    features = {"aerial": torch.randn(1, 8, 4, 4)}
    with pytest.raises(ValueError, match="none of those modalities"):
        head._attend(features)
