"""Direct unit tests for ``fusion.positional.sin_pos_embedding_2d``.

Used by query-based heads to inject spatial position into the per-modality kv tokens.
The encoding is parameter-free + deterministic; these tests pin shape + determinism
without going through any head.
"""
from __future__ import annotations

import pytest
import torch

from fusion.positional import sin_pos_embedding_2d


def test_output_shape_is_flattened_grid_by_d_model():
    """Output is ``(H * W, d_model)``."""
    pe = sin_pos_embedding_2d(4, 6, 16)
    assert pe.shape == (24, 16)


def test_different_grid_sizes_produce_different_shape():
    """``(4, 4)`` and ``(8, 8)`` produce embeddings of different shape.

    The encoding depends only on (row, col) indices, so the first ``min(W, W')`` rows
    of two embeddings with the same row=0 are identical by design — that's the point
    of position-indexed sinusoids. Only the shape differs.
    """
    pe_a = sin_pos_embedding_2d(4, 4, 16)
    pe_b = sin_pos_embedding_2d(8, 8, 16)
    assert pe_a.shape != pe_b.shape


def test_same_grid_size_is_deterministic():
    """Two calls with identical args produce identical tensors (parameter-free encoding)."""
    pe_a = sin_pos_embedding_2d(5, 7, 16)
    pe_b = sin_pos_embedding_2d(5, 7, 16)
    assert torch.equal(pe_a, pe_b)


def test_d_model_not_divisible_by_four_raises():
    """``d_model`` must split evenly into ``(row sin, row cos, col sin, col cos)``."""
    with pytest.raises(ValueError, match="divisible by 4"):
        sin_pos_embedding_2d(4, 4, 6)


def test_embedding_has_finite_nontrivial_variance():
    """Encoding is not all-zeros and not exploding — a sanity check on the frequency bank."""
    pe = sin_pos_embedding_2d(8, 8, 16)
    assert torch.isfinite(pe).all()
    var = pe.var().item()
    assert 1e-3 < var < 10.0
