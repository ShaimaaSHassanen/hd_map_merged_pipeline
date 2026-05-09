"""``fusion.positional.sin_pos_embedding_anchor_xy`` — DAB-DETR anchor PE."""
from __future__ import annotations

import math

import pytest
import torch

from fusion.positional import sin_pos_embedding_anchor_xy


def test_anchor_pe_output_shape():
    anchors = torch.zeros(7, 2)
    pe = sin_pos_embedding_anchor_xy(anchors, d_model=16)
    assert pe.shape == (7, 16)


def test_anchor_pe_distinct_anchors_produce_distinct_embeddings():
    """Two queries at different anchors must get different positional embeddings."""
    anchors = torch.tensor([[-0.5, 0.0], [0.5, 0.0]])
    pe = sin_pos_embedding_anchor_xy(anchors, d_model=16)
    assert not torch.allclose(pe[0], pe[1]), \
        "different anchors must produce different positional embeddings"


def test_anchor_pe_zero_anchor_gives_known_pattern():
    """At anchor (0, 0), sin terms are zero and cos terms are one — the canonical DAB anchor PE."""
    anchors = torch.zeros(1, 2)
    pe = sin_pos_embedding_anchor_xy(anchors, d_model=16)
    # First quarter (0:4) is sin(x), second quarter (4:8) is cos(x), then sin(y), cos(y).
    assert torch.allclose(pe[0, 0:4], torch.zeros(4))
    assert torch.allclose(pe[0, 4:8], torch.ones(4))
    assert torch.allclose(pe[0, 8:12], torch.zeros(4))
    assert torch.allclose(pe[0, 12:16], torch.ones(4))


def test_anchor_pe_requires_d_model_divisible_by_4():
    anchors = torch.zeros(1, 2)
    with pytest.raises(ValueError, match="divisible by 4"):
        sin_pos_embedding_anchor_xy(anchors, d_model=10)


def test_anchor_pe_rejects_wrong_shape():
    """Anchors must be (N, 2)."""
    bad = torch.zeros(5, 3)
    with pytest.raises(ValueError, match="\\(N, 2\\)"):
        sin_pos_embedding_anchor_xy(bad, d_model=16)


def test_anchor_pe_x_and_y_dimensions_independent():
    """Changing only x must change only the x-half of the encoding (first half of channels)."""
    base = torch.tensor([[0.3, 0.4]])
    diff_x = torch.tensor([[-0.3, 0.4]])  # same y
    pe_base = sin_pos_embedding_anchor_xy(base, d_model=16)
    pe_diff = sin_pos_embedding_anchor_xy(diff_x, d_model=16)
    # x-half (0:8) must differ
    assert not torch.allclose(pe_base[0, 0:8], pe_diff[0, 0:8])
    # y-half (8:16) must be identical
    assert torch.allclose(pe_base[0, 8:16], pe_diff[0, 8:16])
