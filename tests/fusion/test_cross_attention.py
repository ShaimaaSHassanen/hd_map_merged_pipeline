"""``fusion.CrossAttentionBlock`` — multi-head cross-attention with modality filtering.

PR-6's foundational module for cross-modal fusion. Pins:

1. **Shape contract**: ``(B, N, D)`` queries + ``{modality: (B, M_i, D)}`` kv → ``(B, N, D)``.
2. **``attend_to`` filter**: only listed modalities participate; non-listed kv entries are
   ignored (so a multi-modal head can be selective without rebuilding the kv dict).
3. **Empty ``attend_to`` raises**: prevents silent zero-attention edge cases.
4. **Gradient flow**: backward through both queries and kv produces non-zero grads.
5. **Single-modality reduction**: ``attend_to=["ground"]`` with one entry in kv is the
   Phase-1 default — block reduces to self-attention, output finite, residual + norm fire.
"""
from __future__ import annotations

import pytest
import torch

from fusion.cross_attention import CrossAttentionBlock


def _block(d_model: int = 8, num_heads: int = 2) -> CrossAttentionBlock:
    torch.manual_seed(0)
    return CrossAttentionBlock(d_model=d_model, num_heads=num_heads)


def test_forward_shape_single_modality():
    """``attend_to=["ground"]`` returns a tensor with the same shape as ``queries``."""
    block = _block()
    queries = torch.randn(2, 16, 8)
    kv = {"ground": torch.randn(2, 16, 8)}
    out = block(queries, kv, attend_to=["ground"])
    assert out.shape == queries.shape


def test_forward_shape_multi_modality():
    """``attend_to=["ground", "aerial"]`` concatenates kv along seq-dim; output shape unchanged."""
    block = _block()
    queries = torch.randn(2, 16, 8)
    kv = {"ground": torch.randn(2, 16, 8), "aerial": torch.randn(2, 32, 8)}
    out = block(queries, kv, attend_to=["ground", "aerial"])
    assert out.shape == queries.shape  # output is keyed by queries, not by kv length


def test_attend_to_filters_kv_dict():
    """A modality present in ``kv_per_branch`` but absent from ``attend_to`` is ignored.

    Verified by: with ``attend_to=["ground"]`` the output is invariant under changes to
    the ``aerial`` kv entry — only ``ground`` participates.
    """
    torch.manual_seed(42)
    block = _block()
    queries = torch.randn(1, 4, 8)
    ground = torch.randn(1, 4, 8)
    aerial_a = torch.randn(1, 4, 8)
    aerial_b = torch.randn(1, 4, 8) * 100  # wildly different aerial features
    out_a = block(queries, {"ground": ground, "aerial": aerial_a}, attend_to=["ground"])
    out_b = block(queries, {"ground": ground, "aerial": aerial_b}, attend_to=["ground"])
    torch.testing.assert_close(out_a, out_b)


def test_empty_attend_to_raises_value_error():
    """An empty ``attend_to`` list is a programmer error — silent identity is the wrong default."""
    block = _block()
    queries = torch.randn(1, 4, 8)
    with pytest.raises(ValueError, match="attend_to"):
        block(queries, {"ground": torch.randn(1, 4, 8)}, attend_to=[])


def test_missing_attend_to_modality_raises_key_error():
    """A modality listed in ``attend_to`` but absent from ``kv_per_branch`` raises ``KeyError``.

    The dispatcher (trainer / runner) is responsible for populating every modality the head
    declares; a missing one is a wiring bug, not something the block should paper over.
    """
    block = _block()
    queries = torch.randn(1, 4, 8)
    with pytest.raises(KeyError):
        block(queries, {"ground": torch.randn(1, 4, 8)}, attend_to=["ground", "aerial"])


def test_gradient_flows_through_both_queries_and_kv():
    """Backward through the block populates grads on both query and kv tensors."""
    block = _block()
    queries = torch.randn(1, 4, 8, requires_grad=True)
    kv = torch.randn(1, 4, 8, requires_grad=True)
    out = block(queries, {"ground": kv}, attend_to=["ground"])
    out.sum().backward()
    assert queries.grad is not None
    assert kv.grad is not None
    assert torch.any(queries.grad != 0)
    assert torch.any(kv.grad != 0)


def test_single_modality_reduces_to_self_attention_finite_output():
    """``attend_to=["ground"]`` with the ground tensor as kv is the Phase-1 default.

    Reduces to self-attention; output is finite (residual + LayerNorm fire correctly) and
    differs from the raw input (the attention layer is learnable, not identity).
    """
    block = _block()
    queries = torch.randn(2, 16, 8)
    out = block(queries, {"ground": queries}, attend_to=["ground"])
    assert torch.isfinite(out).all()
    # Output is NOT identical to queries — block is a learnable transformer layer.
    assert not torch.allclose(out, queries)
