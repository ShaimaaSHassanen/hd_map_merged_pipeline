"""Pin ``PolygonDecoder`` registration + construction shape contract."""
from __future__ import annotations

import torch

import decoders  # noqa: F401  (registry side-effects)
from core.registry import registry
from decoders.polygon import PolygonDecoder


def test_polygon_decoder_registered_under_expected_key():
    assert registry.get_decoder("decoder:polygon") is PolygonDecoder


def test_polygon_decoder_forward_returns_vertices():
    decoder = PolygonDecoder(d_model=8, num_points=4)
    queries = torch.randn(2, 3, 8)
    out = decoder(queries)
    assert out["geometry"].shape == (2, 3, 4, 3)
    assert out["presence"].shape == (2, 3)
