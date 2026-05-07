"""Shared query → geometry decoder kernel.

Both :class:`decoders.PolylineDecoder` and :class:`decoders.PolygonDecoder` use this
kernel — the only difference between them is the semantic label ("control points" vs
"vertices") and which head subscribes. The decoder itself is shape-agnostic: emits a
``(batch, num_queries, num_points, 3)`` float tensor plus a per-query presence logit.

Architecture: small per-query multi-layer-perceptron trunk + linear presence head + linear
geometry head. Geometry is in the sample's vehicle reference frame; the calling head
back-projects to UTM via :func:`core.vrf.vrf_to_utm` before emitting :class:`MapElement`.
"""
from __future__ import annotations

import torch
from torch import nn


def _trunk(d_model: int, hidden: int, num_layers: int = 2) -> nn.Sequential:
    layers: list[nn.Module] = []
    in_dim = d_model
    for _ in range(num_layers):
        layers.append(nn.Linear(in_dim, hidden))
        layers.append(nn.GELU())
        in_dim = hidden
    return nn.Sequential(*layers)


class QueryGeometryDecoder(nn.Module):
    """Shared kernel for polyline / polygon geometry decoding.

    Output dict keys:

    - ``presence`` — ``(batch, num_queries)`` pre-sigmoid logits.
      ``sigmoid(presence) > τ`` marks queries that fired.
    - ``geometry`` — ``(batch, num_queries, num_points, 3)`` control points (polyline) or
      vertices (polygon) in vehicle reference frame.
    """

    def __init__(self, d_model: int, num_points: int, hidden: int | None = None) -> None:
        super().__init__()
        self.d_model = int(d_model)
        self.num_points = int(num_points)
        hidden = hidden or d_model
        self.trunk = _trunk(self.d_model, hidden)
        self.presence_head = nn.Linear(hidden, 1)
        self.geometry_head = nn.Linear(hidden, self.num_points * 3)

    def forward(self, queries: torch.Tensor) -> dict[str, torch.Tensor]:
        B, N, _ = queries.shape
        h = self.trunk(queries)
        presence = self.presence_head(h).squeeze(-1)
        geometry = self.geometry_head(h).view(B, N, self.num_points, 3)
        return {"presence": presence, "geometry": geometry}


__all__ = ["QueryGeometryDecoder"]
