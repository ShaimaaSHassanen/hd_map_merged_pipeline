"""Focused test for ``SegFormerBackbone``.

The ground-branch smoke test exercises the backbone indirectly. This test makes sure the
backbone alone builds without ImageNet weights and produces an output at the input resolution.
"""
import pytest
import torch

# Skip the test if `transformers` isn't installed (matches the smoke-test pattern).
pytest.importorskip("transformers")


def test_segformer_backbone_b0_pretrained_false_forward_shape():
    """``SegFormerBackbone(MiT-B0, pretrained=False)`` forwards on (1, 3, 256, 256) at full res."""
    from branches.ground.backbone import SegFormerBackbone

    torch.manual_seed(0)
    backbone = SegFormerBackbone(variant="MiT-B0", pretrained=False)
    backbone.eval()

    x = torch.randn(1, 3, 256, 256)
    with torch.no_grad():
        out = backbone(x)

    assert out.shape == (1, backbone.out_channels, 256, 256)
    # Default decoder_channels is 256 (per backbone.py).
    assert backbone.out_channels == 256
    assert torch.isfinite(out).all()


def test_segformer_backbone_unknown_variant_raises():
    """An unknown variant string is rejected with a helpful ValueError."""
    from branches.ground.backbone import SegFormerBackbone

    with pytest.raises(ValueError, match="Unknown SegFormer variant"):
        SegFormerBackbone(variant="MiT-Bogus", pretrained=False)


def test_segformer_backbone_rejects_non_3channel_input():
    """The backbone enforces (B, 3, H, W) — wrong channel count raises ValueError."""
    from branches.ground.backbone import SegFormerBackbone

    backbone = SegFormerBackbone(variant="MiT-B0", pretrained=False)
    backbone.eval()
    bad = torch.randn(1, 1, 256, 256)
    with pytest.raises(ValueError, match=r"\(B, 3, H, W\)"):
        backbone(bad)
