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


def test_polyline_head_holds_learnable_dab_queries_with_correct_shape():
    """DAB-DETR query split: anchor_xy (per-query 2D position) + content_query (per-query content).

    Both are learnable nn.Parameters. anchor_xy is initialized on a grid (deterministic
    spatial spread, not random) so queries start with distinct spatial diversity.
    """
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=7, num_attn_heads=2)
    assert head.anchor_xy.shape == (7, 2)
    assert head.anchor_xy.requires_grad
    assert head.content_query.shape == (7, 8)
    assert head.content_query.requires_grad
    # Anchors must span [-1, 1] (BEV-normalized), not collapsed at zero.
    assert head.anchor_xy.min().item() >= -1.0
    assert head.anchor_xy.max().item() <= 1.0
    assert head.anchor_xy.std().item() > 0.1, "anchors should be spread out, not collapsed"


def test_polyline_head_default_decoder_layer_count_is_three():
    """MapTR-class default: 3 decoder layers (self-attn + cross-attn + FFN per layer)."""
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    assert head.num_decoder_layers == 3
    assert len(head.decoder_layers) == 3


def test_polyline_head_decoder_layer_count_is_configurable():
    """The ``num_decoder_layers`` kwarg drives the depth of the decoder stack."""
    head = _CurbLikeHead(
        decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2,
        num_decoder_layers=5,
    )
    assert head.num_decoder_layers == 5
    assert len(head.decoder_layers) == 5


def test_polyline_head_anchor_xy_grid_init_distinct_per_query():
    """anchor_xy initializes on a grid so every query starts at a distinct spatial position.

    Pin: no two queries share the same anchor — symmetry is broken from step 0. This is the
    direct fix for the DETR pathology where every query collapses to the same prediction.
    """
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=9, num_attn_heads=2)
    anchors = head.anchor_xy.detach()
    n = anchors.shape[0]
    pairwise = (anchors[:, None, :] - anchors[None, :, :]).norm(dim=-1)
    pairwise[range(n), range(n)] = float("inf")
    assert pairwise.min().item() > 0.05, "no two queries should share the same initial anchor"


def test_polyline_head_geometry_offset_by_anchor_at_inference(tmp_path):
    """Predictions land near each query's anchor (in metres), not collapsed to ego.

    Regression for the bug where the geometry decoder output absolute VRF coords from a
    near-zero MLP at init → every prediction landed at ego (VRF origin). With the DAB
    anchor offset, the decoder output is treated as a delta from the per-query anchor.
    """
    import numpy as np
    from loaders.bev_image import BEV_HALF_EXTENT_M

    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    # Force the geometry decoder MLP to output exactly zero so we isolate the anchor effect.
    head.decoder.geometry_head.weight.data.zero_()
    head.decoder.geometry_head.bias.data.zero_()
    # Force presence to fire on every query so forward_inference emits all of them.
    head.presence_threshold = -1.0
    head.decoder.presence_head.weight.data.zero_()
    head.decoder.presence_head.bias.data.fill_(1.0)

    sample = _gt_sample()
    features = _features(in_channels=8)
    with torch.no_grad():
        elements = head.forward_inference({"ground": features}, sample)
    assert len(elements) == 4

    # Per-query anchors in normalized BEV → expected centroid in VRF metres.
    expected_anchor_metres = head.anchor_xy.detach().numpy() * BEV_HALF_EXTENT_M
    # Each emitted element's geometry is converted to UTM by the head; convert back to VRF
    # by subtracting the sample pose.
    pose = sample.sample_pose
    for el, expected_xy in zip(elements, expected_anchor_metres):
        utm_xy = el.geometry.points[0, :2]
        vrf_xy = np.array([
            (utm_xy[0] - pose.x_utm) * np.cos(np.deg2rad(-pose.yaw_deg))
            - (utm_xy[1] - pose.y_utm) * np.sin(np.deg2rad(-pose.yaw_deg)),
            (utm_xy[0] - pose.x_utm) * np.sin(np.deg2rad(-pose.yaw_deg))
            + (utm_xy[1] - pose.y_utm) * np.cos(np.deg2rad(-pose.yaw_deg)),
        ])
        assert np.allclose(vrf_xy, expected_xy, atol=1e-3), \
            f"expected vertex 0 at anchor {expected_xy}, got VRF {vrf_xy}"


def test_polyline_head_dn_disabled_by_default():
    """Default ``dn.enabled=False`` — compute_loss takes the matching-only path."""
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    assert head.dn.enabled is False


def test_polyline_head_dn_enabled_propagates_loss_to_dn_content_embedding():
    """With DN enabled in training mode, the matching loss + DN reconstruction loss
    both flow gradients to ``dn_content_embedding`` (which is used only by the dn path).
    """
    from training.dn_training import DNConfig

    head = _CurbLikeHead(
        decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2,
        dn=DNConfig(enabled=True, groups=1, max_M=4, noise_scale_pos=0.4,
                    loss_weight=1.0),
    )
    head.train()
    sample = _gt_sample()
    features = _features(in_channels=8)
    loss = head.compute_loss({"ground": features}, [sample])
    assert torch.isfinite(loss)
    loss.backward()
    assert head.dn_content_embedding.grad is not None
    assert head.dn_content_embedding.grad.abs().sum() > 0, \
        "DN path must produce gradient on dn_content_embedding when enabled"


def test_polyline_head_dn_does_not_run_at_eval_time():
    """``forward_inference`` must NOT touch the DN path even when dn.enabled=True."""
    from training.dn_training import DNConfig

    head = _CurbLikeHead(
        decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2,
        dn=DNConfig(enabled=True),
    )
    head.eval()
    sample = _gt_sample()
    features = _features(in_channels=8)
    with torch.no_grad():
        elements = head.forward_inference({"ground": features}, sample)
    # forward_inference uses _attend (matching only) — never touches dn path.
    # Just confirm it returns a list and doesn't crash.
    assert isinstance(elements, list)


def test_project_anchors_2d_anchors_2d_content_matching_path_shape():
    """Matching-path call shape: anchor (N, 2) + content (N, D) → (B, N, D) each."""
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=5, num_attn_heads=2)
    anchor_xy = torch.randn(5, 2)
    content = torch.randn(5, 8)
    queries, query_pos = head._project_anchors_to_query(anchor_xy, content, batch_size=3)
    assert queries.shape == (3, 5, 8)
    assert query_pos.shape == (3, 5, 8)


def test_project_anchors_3d_anchors_1d_content_dn_path_shape():
    """DN-path call shape: per-sample anchors (B, M, 2) + single broadcast content (D,) → (B, M, D)."""
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    anchor_xy = torch.randn(2, 6, 2)
    content = torch.randn(8)
    queries, query_pos = head._project_anchors_to_query(anchor_xy, content, batch_size=2)
    assert queries.shape == (2, 6, 8)
    assert query_pos.shape == (2, 6, 8)


def test_project_anchors_2d_anchors_1d_content_broadcasts_content_per_query():
    """Mixed: shared anchor (N, 2) + single content vector (D,) → (B, N, D) with content broadcast.

    Every query in the batch receives the same content vector.
    """
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    anchor_xy = torch.randn(4, 2)
    content = torch.randn(8)
    queries, query_pos = head._project_anchors_to_query(anchor_xy, content, batch_size=3)
    assert queries.shape == (3, 4, 8)
    assert query_pos.shape == (3, 4, 8)
    # Every (batch, query) slot must hold the same content vector — pure broadcast.
    for b in range(3):
        for n in range(4):
            assert torch.allclose(queries[b, n], content)


def test_project_anchors_3d_anchors_2d_content_broadcasts_content_per_batch():
    """Mixed: per-sample anchors (B, M, 2) + per-query content (M, D) → (B, M, D) with content broadcast over B."""
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    anchor_xy = torch.randn(2, 5, 2)
    content = torch.randn(5, 8)
    queries, query_pos = head._project_anchors_to_query(anchor_xy, content, batch_size=2)
    assert queries.shape == (2, 5, 8)
    assert query_pos.shape == (2, 5, 8)
    # Same content rows should appear in every batch element.
    assert torch.allclose(queries[0], queries[1])


def test_run_matching_dn_concat_splits_outputs_by_count():
    """Output split honors (matching first N, dn last num_dn) — pin the split contract."""
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    B, N, M, D = 2, 4, 6, 8
    matching_q = torch.randn(B, N, D)
    matching_pos = torch.randn(B, N, D)
    dn_q = torch.randn(B, M, D)
    dn_pos = torch.randn(B, M, D)
    dn_valid = torch.ones(B, M, dtype=torch.bool)
    kv = {"ground": torch.randn(B, 16, D)}
    with torch.no_grad():
        m_out, dn_out = head._run_matching_dn_concat(
            matching_q, matching_pos, dn_q, dn_pos, dn_valid, kv, ["ground"],
        )
    assert m_out.shape == (B, N, D)
    assert dn_out.shape == (B, M, D)


def test_run_matching_dn_concat_matching_independent_of_dn_content():
    """Per the DN attn mask, matching → dn self-attention is blocked.

    Therefore changing the dn queries' content must not affect the matching half of the
    decoder output. (Cross-attention is independent because both halves see the same kv,
    and the FFN is per-token.)
    """
    torch.manual_seed(0)
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    B, N, M, D = 2, 4, 5, 8
    matching_q = torch.randn(B, N, D)
    matching_pos = torch.randn(B, N, D)
    dn_q_a = torch.randn(B, M, D)
    dn_q_b = torch.randn(B, M, D)
    dn_pos = torch.randn(B, M, D)
    dn_valid = torch.ones(B, M, dtype=torch.bool)
    kv = {"ground": torch.randn(B, 12, D)}
    with torch.no_grad():
        m_out_a, _ = head._run_matching_dn_concat(
            matching_q, matching_pos, dn_q_a, dn_pos, dn_valid, kv, ["ground"],
        )
        m_out_b, _ = head._run_matching_dn_concat(
            matching_q, matching_pos, dn_q_b, dn_pos, dn_valid, kv, ["ground"],
        )
    assert torch.allclose(m_out_a, m_out_b, atol=1e-5), \
        "matching slice must be independent of dn content (attn mask blocks matching → dn)"


def test_run_matching_dn_concat_padded_dn_slots_produce_no_nan():
    """Fully-padded dn slots (valid=False) propagate without NaN — key-padding mask suppresses them."""
    head = _CurbLikeHead(decoder=_polyline_decoder(), in_channels=8, num_queries=4, num_attn_heads=2)
    head.eval()
    B, N, M, D = 1, 4, 4, 8
    matching_q = torch.randn(B, N, D)
    matching_pos = torch.randn(B, N, D)
    dn_q = torch.randn(B, M, D)
    dn_pos = torch.randn(B, M, D)
    # Half the dn slots padded.
    dn_valid = torch.tensor([[True, True, False, False]])
    kv = {"ground": torch.randn(B, 10, D)}
    with torch.no_grad():
        m_out, dn_out = head._run_matching_dn_concat(
            matching_q, matching_pos, dn_q, dn_pos, dn_valid, kv, ["ground"],
        )
    assert torch.isfinite(m_out).all()
    assert torch.isfinite(dn_out).all()


def test_polygon_head_dn_enabled_propagates_loss_to_dn_content_embedding():
    """Polygon counterpart to the polyline DN smoke: DN reconstruction loss flows gradient
    to ``dn_content_embedding`` when enabled in training mode. Catches polygon-specific
    bugs in the dn reconstruction loss path (perm-equivariant L1 over polygon permutations).
    """
    from training.dn_training import DNConfig

    head = _PolyLikeHead(
        decoder=_polygon_decoder(), in_channels=8, num_queries=4, num_attn_heads=2,
    )
    # _PolyLikeHead doesn't accept ``dn`` in __init__; assign post-construction.
    head.dn = DNConfig(enabled=True, groups=1, max_M=4, noise_scale_pos=0.4, loss_weight=1.0)
    head.train()
    sample = _gt_sample()
    features = _features(in_channels=8)
    loss = head.compute_loss({"ground": features}, [sample])
    assert torch.isfinite(loss)
    loss.backward()
    assert head.dn_content_embedding.grad is not None
    assert head.dn_content_embedding.grad.abs().sum() > 0, \
        "DN path must produce gradient on dn_content_embedding for polygon heads too"


def test_polygon_head_dn_does_not_run_at_eval_time():
    """``forward_inference`` on a polygon head with DN enabled bypasses the DN path."""
    from training.dn_training import DNConfig

    head = _PolyLikeHead(
        decoder=_polygon_decoder(), in_channels=8, num_queries=4, num_attn_heads=2,
    )
    head.dn = DNConfig(enabled=True)
    head.eval()
    sample = _gt_sample()
    features = _features(in_channels=8)
    with torch.no_grad():
        elements = head.forward_inference({"ground": features}, sample)
    assert isinstance(elements, list)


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
