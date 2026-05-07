"""Parameter-free positional embeddings for cross-attention.

Cross-attention without positional information is permutation-invariant on its key/value
sequence — the model can't tell which feature token came from which spatial position. For
BEV features that's catastrophic: queries can't learn "look at the front-left corner" if
every position looks identical.

The standard fix is **sinusoidal positional encoding**: add a fixed pattern of sines and
cosines at different frequencies to each token, encoding the token's row + column index.
The encoding is parameter-free and the same encoding works at any resolution; queries
learn to read positions out of it.

Used by query-based heads when flattening backbone feature maps into key/value sequences
for :class:`CrossAttentionBlock`. Phase 3 multi-modal heads compute one encoding per
modality (each modality has its own spatial resolution).
"""
from __future__ import annotations

import math

import torch


def sin_pos_embedding_2d(
    height: int,
    width: int,
    d_model: int,
    *,
    device: torch.device | None = None,
    dtype: torch.dtype = torch.float32,
) -> torch.Tensor:
    """Return a ``(height * width, d_model)`` 2D sinusoidal positional embedding.

    Half of the channels encode the row index, the other half encode the column index.
    Within each half, alternating channels are sine / cosine at geometrically-spaced
    frequencies (DETR convention).

    Requires ``d_model % 4 == 0`` so each axis gets ``d_model // 2`` channels split into
    sine + cosine pairs.
    """
    if d_model % 4 != 0:
        raise ValueError(f"d_model must be divisible by 4 for 2D sinusoidal encoding; got {d_model}")
    half = d_model // 2
    pair_count = half // 2

    omega = torch.arange(pair_count, device=device, dtype=dtype)
    omega = 1.0 / (10000 ** (omega / pair_count))  # (pair_count,)

    rows = torch.arange(height, device=device, dtype=dtype).unsqueeze(-1)   # (height, 1)
    cols = torch.arange(width, device=device, dtype=dtype).unsqueeze(-1)    # (width, 1)

    row_freq = rows * omega                                                  # (height, pair_count)
    col_freq = cols * omega                                                  # (width, pair_count)

    pe = torch.zeros((height, width, d_model), device=device, dtype=dtype)
    pe[:, :, 0:pair_count] = torch.sin(row_freq).unsqueeze(1).expand(height, width, pair_count)
    pe[:, :, pair_count:half] = torch.cos(row_freq).unsqueeze(1).expand(height, width, pair_count)
    pe[:, :, half:half + pair_count] = torch.sin(col_freq).unsqueeze(0).expand(height, width, pair_count)
    pe[:, :, half + pair_count:d_model] = torch.cos(col_freq).unsqueeze(0).expand(height, width, pair_count)
    return pe.reshape(height * width, d_model)


__all__ = ["sin_pos_embedding_2d"]
