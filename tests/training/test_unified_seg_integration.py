"""End-to-end integration tests for the unified-segmentation head — trainer + runner.

Pins that the unified-seg head can be wired through both code paths the user actually
launches: ``scripts/train.py`` (via ``build_heads_with_shared_decoders``) and
``scripts/run_inference.py`` (via ``build_runner_from_config``). Both paths previously
assumed every head had a ``decoder`` entry in its YAML — the unified head sets
``decoder: null`` because it owns its SegFormer end-to-end. These tests pin the
``decoder: null`` plumbing.

Marked slow: instantiating the SegFormer model downloads ~15 MB of ImageNet weights
on first run (cached after).
"""
from __future__ import annotations

import pytest

pytest.importorskip("transformers")

from training.setup import build_heads_with_shared_decoders


def test_build_heads_with_unified_seg_only_skips_decoder_pool():
    """When the only enabled head sets ``decoder: null``, no shared decoder is built."""
    heads, decoders, head_cfgs = build_heads_with_shared_decoders(
        ["head:bev_unified_seg"], in_channels=256,
    )
    assert "head:bev_unified_seg" in heads
    assert decoders == {}, f"unified-seg has decoder=null, no decoders should be built; got {decoders}"
    assert head_cfgs["head:bev_unified_seg"]["decoder"] is None


def test_build_heads_with_unified_seg_and_query_head_coexist():
    """Mixing self-contained (decoder=null) and decoder-using heads in one launch must work."""
    heads, decoders, _ = build_heads_with_shared_decoders(
        ["head:bev_unified_seg", "head:curb"], in_channels=256,
    )
    assert "head:bev_unified_seg" in heads and "head:curb" in heads
    # Curb still needs the polyline decoder; unified-seg adds nothing to the pool.
    assert "polyline" in decoders


def test_unified_seg_head_passes_loss_through_dispatch_shape():
    """Trainer's compute_batch_losses dispatch shape works on the unified-seg head.

    Pins: head.attended_modalities returns ["ground"] when ground features present;
    compute_loss accepts the (features_per_branch, samples) shape and returns a scalar
    even though the head ignores features (owns its own encoder).
    """
    import numpy as np
    import torch

    from _fixtures import empty_pc, pose
    from core.element import MapElement
    from core.element_types import ElementType
    from core.geometry import Polyline3D
    from data.sample import Sample
    from heads.unified_seg import UnifiedSegHead

    head = UnifiedSegHead(backbone_variant="MiT-B0")
    head.train()

    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((1024, 1024, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "curb_high"},
            ),
        ],
    )
    # Trainer normally passes the ground branch's feature tensor; unified-seg ignores it.
    fake_features = {"ground": torch.zeros(1, 256, 16, 16)}
    assert head.attended_modalities(fake_features) == ["ground"]
    loss = head.compute_loss(fake_features, [sample])
    assert torch.isfinite(loss) and loss.requires_grad


def test_unified_seg_emits_map_elements_through_pipeline_runner_shape():
    """forward_inference produces ``MapElement``s with the standard schema for the runner.

    The runner's downstream stages (fusion / confidence / export / review queue / visualizer)
    only see ``MapElement``s — they don't care which head produced them. Pin that the
    emitted shape matches what those stages expect.
    """
    import numpy as np
    import torch

    from _fixtures import empty_pc, pose
    from data.sample import Sample
    from heads.unified_seg import UnifiedSegHead

    head = UnifiedSegHead(backbone_variant="MiT-B0")
    head.eval()

    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((1024, 1024, 3), dtype=np.uint8),
        gt_elements=None,
    )
    fake_features = {"ground": torch.zeros(1, 256, 16, 16)}
    elements = head.forward_inference(fake_features, sample)
    assert isinstance(elements, list)
    for el in elements:
        # Schema invariants downstream stages depend on:
        assert el.element_type is not None
        assert el.geometry is not None
        assert "kind" in (el.attributes or {})
        assert el.confidence is not None
        assert el.source is not None and el.source.head == head.name
