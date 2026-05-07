"""Direct tests for ``decoders._query_geometry.QueryGeometryDecoder``.

Pins the shape contract — both ``PolylineDecoder`` and ``PolygonDecoder`` are
zero-body subclasses of this kernel, so changing the kernel's output keys / shapes
ripples to every polyline + polygon head. Also pins the ``register_decoder`` round-trip
through ``core.registry`` for the two registered concrete subclasses.
"""
from __future__ import annotations

import torch

import decoders  # noqa: F401  (registry side-effects)
from core.registry import registry
from decoders._query_geometry import QueryGeometryDecoder
from decoders.polygon import PolygonDecoder
from decoders.polyline import PolylineDecoder


def test_forward_returns_presence_and_geometry_with_expected_shapes():
    decoder = QueryGeometryDecoder(d_model=8, num_points=5)
    queries = torch.randn(2, 4, 8)
    out = decoder(queries)
    assert set(out.keys()) == {"presence", "geometry"}
    assert out["presence"].shape == (2, 4)
    assert out["geometry"].shape == (2, 4, 5, 3)


def test_hidden_defaults_to_d_model():
    decoder = QueryGeometryDecoder(d_model=16, num_points=3)
    queries = torch.randn(1, 2, 16)
    out = decoder(queries)
    assert out["geometry"].shape == (1, 2, 3, 3)


def test_concrete_subclasses_register_under_expected_keys():
    assert registry.get_decoder("decoder:polyline") is PolylineDecoder
    assert registry.get_decoder("decoder:polygon") is PolygonDecoder


def test_concrete_subclasses_inherit_kernel_forward():
    polyline = PolylineDecoder(d_model=8, num_points=4)
    polygon = PolygonDecoder(d_model=8, num_points=4)
    queries = torch.randn(1, 3, 8)
    poly_out = polyline(queries)
    polygon_out = polygon(queries)
    assert poly_out["geometry"].shape == (1, 3, 4, 3)
    assert polygon_out["geometry"].shape == (1, 3, 4, 3)
