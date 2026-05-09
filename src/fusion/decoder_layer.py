"""Standard transformer-decoder layer: self-attn → cross-attn → FFN.

Single building block of the multi-layer decoder used by every :class:`heads.QueryHead`.
Each layer applies, in order:

1. **Self-attention** between queries (with optional ``attn_mask`` for
   :class:`heads.QueryHead`'s denoising-training partition). Queries optionally carry a
   positional embedding ``query_pos`` (DAB-DETR formulation: ``Q = K = C + P, V = C``).
2. **Cross-attention** from queries (positionally embedded) to the per-modality feature
   token sequences listed in ``attend_to``.
3. **FFN** (Linear → GELU → Linear).

Each sub-layer has a residual connection + LayerNorm (post-norm variant — matches the
original DETR decoder layer for compatibility with reference implementations and
checkpoints). ``QueryHead`` stacks ``num_decoder_layers`` of these.
"""
from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F


class DecoderLayer(nn.Module):
    """Single transformer-decoder layer (self-attn + cross-attn + FFN) with multi-modal kv.

    Forward shape contract:

    - ``queries``: ``(B, N, D)`` — query content embeddings.
    - ``kv_per_modality``: ``dict[str, Tensor]`` keyed by ``Branch.modality`` — each value
      shape ``(B, L_modality, D)``. Listed modalities are concatenated along the sequence
      dimension to form the cross-attention key/value.
    - ``attend_to``: ``list[str]`` — selects which modalities participate. Empty raises
      :class:`ValueError`. Modalities listed but missing raise :class:`KeyError` (caller
      bug — the dispatcher should have populated them).
    - ``query_pos``: optional ``(B, N, D)`` positional embedding for queries (DAB-DETR
      style). When ``None``, attention runs without query positional information.
    - ``attn_mask``: optional ``(N, N)`` boolean / float mask for self-attention. ``True``
      / ``-inf`` entries forbid attention. Used by DN-DETR's denoising-vs-matching
      partition (preventing matching queries from seeing denoising queries and vice-versa).

    Output: ``(B, N, D)``, same shape as ``queries``.
    """

    def __init__(
        self,
        d_model: int,
        num_heads: int = 4,
        ffn_hidden: int | None = None,
        dropout: float = 0.0,
    ) -> None:
        super().__init__()
        self.d_model = int(d_model)
        self.num_heads = int(num_heads)
        self.ffn_hidden = int(ffn_hidden) if ffn_hidden is not None else 4 * self.d_model

        self.self_attn = nn.MultiheadAttention(
            embed_dim=self.d_model, num_heads=self.num_heads,
            dropout=dropout, batch_first=True,
        )
        self.cross_attn = nn.MultiheadAttention(
            embed_dim=self.d_model, num_heads=self.num_heads,
            dropout=dropout, batch_first=True,
        )
        self.linear1 = nn.Linear(self.d_model, self.ffn_hidden)
        self.linear2 = nn.Linear(self.ffn_hidden, self.d_model)
        self.norm1 = nn.LayerNorm(self.d_model)
        self.norm2 = nn.LayerNorm(self.d_model)
        self.norm3 = nn.LayerNorm(self.d_model)
        self.dropout1 = nn.Dropout(dropout)
        self.dropout2 = nn.Dropout(dropout)
        self.dropout3 = nn.Dropout(dropout)

    @staticmethod
    def _add_pos(x: torch.Tensor, pos: torch.Tensor | None) -> torch.Tensor:
        return x if pos is None else x + pos

    def forward(
        self,
        queries: torch.Tensor,
        kv_per_modality: dict[str, torch.Tensor],
        attend_to: list[str],
        *,
        query_pos: torch.Tensor | None = None,
        attn_mask: torch.Tensor | None = None,
        key_padding_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        if not attend_to:
            raise ValueError("attend_to must be a non-empty list of modality names")

        # Self-attention. DAB-DETR query/key formulation: Q = K = C + P, V = C — positional
        # info enters via Q/K so the attention weights see it, but V stays content-only.
        # ``key_padding_mask`` (B, N) marks padded query slots that no other query should
        # attend to — used by the DN training path to suppress padded denoising slots.
        q = self._add_pos(queries, query_pos)
        sa_out, _ = self.self_attn(
            q, q, queries,
            attn_mask=attn_mask,
            key_padding_mask=key_padding_mask,
            need_weights=False,
        )
        queries = self.norm1(queries + self.dropout1(sa_out))

        # Cross-attention. Queries get positional info; image features carry their own
        # 2D sinusoidal pos enc (added by the caller before flattening into kv tokens).
        kv = torch.cat([kv_per_modality[m] for m in attend_to], dim=1)
        q = self._add_pos(queries, query_pos)
        ca_out, _ = self.cross_attn(q, kv, kv, need_weights=False)
        queries = self.norm2(queries + self.dropout2(ca_out))

        # FFN.
        ffn_out = self.linear2(F.gelu(self.linear1(queries)))
        queries = self.norm3(queries + self.dropout3(ffn_out))
        return queries


__all__ = ["DecoderLayer"]
