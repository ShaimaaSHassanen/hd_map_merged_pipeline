"""Polygon geometry decoder — registry key ``decoder:polygon``.

Maps fused query tokens to a fixed-count list of vertices per query. Used by every
polygon-shaped head: marking polygons today, future closed-shape elements. The
``num_points`` constructor kwarg sets perimeter-vertex count; head GT extractors resample
each polygon to the same count via :func:`branches.ground.targets.resample_polygon`.
"""
from __future__ import annotations

from core.registry import register_decoder
from decoders._query_geometry import QueryGeometryDecoder


@register_decoder("decoder:polygon")
class PolygonDecoder(QueryGeometryDecoder):
    """Polygon decoder — emits ``(batch, num_queries, num_points, 3)`` vertices."""


__all__ = ["PolygonDecoder"]
