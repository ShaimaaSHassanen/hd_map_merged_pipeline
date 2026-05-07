"""Multi-head cross-attention block — the Phase-1-foundational module for cross-modal fusion.

PR-6 (Phase 1) ships this as a scaffold. With single-modality heads (every
``QueryHead.attend_to == ["ground"]``), the block reduces to self-attention over the ground
features — testable today, no architectural change needed at Phase 3 to plug in aerial /
camera modalities. The ``attend_to`` list at call time filters which modalities' features
participate as keys / values, so a Phase-3 head with ``attend_to=["ground", "aerial"]``
just exposes both modalities without any change to the block class.

The block is per-head (not shared) — each :class:`heads.QueryHead` instantiates one inside
its ``__init__``. Sharing across heads is a Phase 3+ optimization once the param budget
matters; Phase 1 prefers per-head independence so different heads can pick different
``num_heads`` / ``dropout`` / cross-modal projection schemes without coupling.
"""
from __future__ import annotations

import torch
from torch import nn


class CrossAttentionBlock(nn.Module):
    """Multi-head cross-attention with residual + LayerNorm.

    Forward shape contract:

    - ``queries``: ``(B, N, D)`` — query tokens; for BEV heads the spatial dimensions are
      flattened (``N = H * W``).
    - ``kv_per_modality``: ``dict[str, Tensor]`` keyed by ``Branch.modality`` — each value
      shape ``(B, M_modality, D)``. ``M`` may differ per modality (different spatial
      resolutions); the block concatenates the listed modalities along the sequence
      dimension before attention.
    - ``attend_to``: ``list[str]`` — selects which modalities participate. Empty list
      raises :class:`ValueError`. Modalities listed in ``attend_to`` but missing from
      ``kv_per_modality`` raise :class:`KeyError` (caller error — the dispatcher should
      have populated them).
    - Output: ``(B, N, D)``, same shape as ``queries``.

    The block is order-agnostic in ``attend_to`` for shape but not for attention values
    (concat order affects attention weights when modalities differ in scale); callers
    should pick a consistent order — typically ``Branch.modality`` insertion order from
    the runner / trainer dispatch loop.
    """

    def __init__(self, d_model: int, num_heads: int = 4, dropout: float = 0.0) -> None:
        super().__init__()
        self.d_model = int(d_model)
        self.num_heads = int(num_heads)
        self.attn = nn.MultiheadAttention(
            embed_dim=self.d_model,
            num_heads=self.num_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.norm = nn.LayerNorm(self.d_model)

    def forward(
        self,
        queries: torch.Tensor,
        kv_per_modality: dict[str, torch.Tensor],
        attend_to: list[str],
    ) -> torch.Tensor:
        if not attend_to:
            raise ValueError("attend_to must be a non-empty list of modality names")
        kv = torch.cat([kv_per_modality[m] for m in attend_to], dim=1)
        attn_out, _ = self.attn(queries, kv, kv, need_weights=False)
        return self.norm(queries + attn_out)


__all__ = ["CrossAttentionBlock"]
