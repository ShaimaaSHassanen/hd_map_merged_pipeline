"""Pin ``PolylineDecoder`` registration + construction shape contract."""
from __future__ import annotations

import torch

import decoders  # noqa: F401  (registry side-effects)
from core.registry import registry
from decoders.polyline import PolylineDecoder


def test_polyline_decoder_registered_under_expected_key():
    assert registry.get_decoder("decoder:polyline") is PolylineDecoder


def test_polyline_decoder_forward_returns_control_points():
    decoder = PolylineDecoder(d_model=8, num_points=4)
    queries = torch.randn(2, 3, 8)
    out = decoder(queries)
    assert out["geometry"].shape == (2, 3, 4, 3)
    assert out["presence"].shape == (2, 3)
