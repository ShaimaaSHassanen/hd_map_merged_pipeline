"""Pin ``training.setup.build_heads_with_shared_decoders``.

The helper is the single construction point for heads + decoders shared by both the
trainer and the inference runner. Two heads referencing the same decoder registry key
must share one decoder instance (the property the active-learning loop relies on so a
per-class classifier fine-tune doesn't re-instantiate the decoder); two heads with
different decoder keys get separate instances. ``head_cfgs`` round-trips the raw YAML
so callers (trainer) can pull ``loss_weight`` without re-loading the file.
"""
from __future__ import annotations

import heads  # noqa: F401  (registry side-effects)
import decoders  # noqa: F401  (registry side-effects)
from decoders.polygon import PolygonDecoder
from decoders.polyline import PolylineDecoder
from training.setup import build_heads_with_shared_decoders


def test_two_polyline_heads_share_one_decoder_instance():
    heads_by_key, decoder_modules, head_cfgs = build_heads_with_shared_decoders(
        ["head:curb", "head:marking_line"], in_channels=8
    )
    assert set(heads_by_key) == {"head:curb", "head:marking_line"}
    # Both heads' decoder references the same instance and only one polyline decoder lives in the dict.
    assert heads_by_key["head:curb"].decoder is heads_by_key["head:marking_line"].decoder
    assert set(decoder_modules) == {"polyline"}
    assert isinstance(decoder_modules["polyline"], PolylineDecoder)


def test_polyline_and_polygon_heads_get_separate_decoder_instances():
    heads_by_key, decoder_modules, _ = build_heads_with_shared_decoders(
        ["head:curb", "head:marking_polygon"], in_channels=8
    )
    assert set(decoder_modules) == {"polyline", "polygon"}
    assert isinstance(decoder_modules["polyline"], PolylineDecoder)
    assert isinstance(decoder_modules["polygon"], PolygonDecoder)
    assert heads_by_key["head:curb"].decoder is decoder_modules["polyline"]
    assert heads_by_key["head:marking_polygon"].decoder is decoder_modules["polygon"]
    assert heads_by_key["head:curb"].decoder is not heads_by_key["head:marking_polygon"].decoder


def test_returned_head_cfgs_are_raw_yaml_dicts():
    _, _, head_cfgs = build_heads_with_shared_decoders(
        ["head:curb", "head:marking_line"], in_channels=8
    )
    assert head_cfgs["head:curb"]["decoder"] == "decoder:polyline"
    assert "loss_weight" in head_cfgs["head:curb"]
    assert head_cfgs["head:marking_line"]["kwargs"]["classes"] == ["solid", "dashed", "stop_line"]
