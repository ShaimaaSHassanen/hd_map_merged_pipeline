"""Polyline geometry decoder — registry key ``decoder:polyline``.

Maps fused query tokens to a fixed-count list of control points per query. Used by every
polyline-shaped head: curbs, marking lines, lane centerlines (road topology). Sharing a
single decoder across these heads means the model learns generic polyline-decoding from
all polyline-shaped supervision at once; per-head specificity lives in the queries +
cross-attention upstream and the per-class classifier downstream.
"""
from __future__ import annotations

from core.registry import register_decoder
from decoders._query_geometry import QueryGeometryDecoder


@register_decoder("decoder:polyline")
class PolylineDecoder(QueryGeometryDecoder):
    """Polyline decoder — emits ``(batch, num_queries, num_points, 3)`` control points."""


__all__ = ["PolylineDecoder"]
