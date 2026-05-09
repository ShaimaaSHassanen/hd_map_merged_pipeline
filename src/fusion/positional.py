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
for cross-attention. Phase 3 multi-modal heads compute one encoding per modality (each
modality has its own spatial resolution).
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


def sin_pos_embedding_anchor_xy(
    anchor_xy: torch.Tensor,
    d_model: int,
) -> torch.Tensor:
    """Sinusoidal positional encoding for ``(N, 2)`` anchor coordinates → ``(N, d_model)``.

    DAB-DETR formulation (eq. 1-2): ``PE(A_q) = Cat(PE(x_q), PE(y_q))`` where each scalar
    PE is a ``d_model // 2``-dim sinusoidal encoding. Used by query-based heads to derive
    a positional query embedding from a per-query learnable 2D anchor in normalized BEV
    space (``anchor_xy ∈ [-1, 1]``).

    Requires ``d_model % 4 == 0`` so each axis gets ``d_model // 2`` channels split into
    sine + cosine pairs.
    """
    if d_model % 4 != 0:
        raise ValueError(f"d_model must be divisible by 4 for anchor encoding; got {d_model}")
    if anchor_xy.dim() != 2 or anchor_xy.shape[-1] != 2:
        raise ValueError(f"anchor_xy must be (N, 2); got {tuple(anchor_xy.shape)}")

    half = d_model // 2
    pair_count = half // 2

    omega = torch.arange(pair_count, device=anchor_xy.device, dtype=anchor_xy.dtype)
    omega = 1.0 / (10000 ** (omega / pair_count))  # (pair_count,)

    # Scale anchors from [-1, 1] to a wider range so sinusoidal frequencies span useful
    # cycles. The scale factor (commonly 2π * temperature) matches the DAB-DETR reference
    # implementation; without it the learned anchors all map to similar PE values early.
    scaled = anchor_xy * (2 * math.pi)
    x_freq = scaled[:, 0:1] * omega    # (N, pair_count)
    y_freq = scaled[:, 1:2] * omega    # (N, pair_count)

    pe = torch.zeros((anchor_xy.shape[0], d_model), device=anchor_xy.device, dtype=anchor_xy.dtype)
    pe[:, 0:pair_count] = torch.sin(x_freq)
    pe[:, pair_count:half] = torch.cos(x_freq)
    pe[:, half:half + pair_count] = torch.sin(y_freq)
    pe[:, half + pair_count:d_model] = torch.cos(y_freq)
    return pe


__all__ = ["sin_pos_embedding_2d", "sin_pos_embedding_anchor_xy"]
