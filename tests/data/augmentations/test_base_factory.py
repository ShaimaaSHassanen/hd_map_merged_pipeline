"""``build_augmenters_from_config`` — string-keyed factory + chain ordering.

Augmenters resolve through a ``type`` key against a small lazy registry. Tests pin the
happy path (one entry per registered type), the empty-spec / ``None`` no-op, and the two
documented error spellings (unknown type, missing ``type`` key).
"""
from __future__ import annotations

import pytest

from data.augmentations import (
    Augmenter,
    BEVColorJitter,
    BEVRandomFlip,
    build_augmenters_from_config,
)


def test_empty_spec_returns_empty_list():
    """``None`` → ``[]``; ``[]`` → ``[]``."""
    assert build_augmenters_from_config(None) == []
    assert build_augmenters_from_config([]) == []


def test_known_types_resolve_to_augmenter_instances():
    """Each registered ``type`` resolves to its augmenter class with kwargs forwarded."""
    spec = [
        {"type": "random_flip", "axis": "horizontal", "p": 1.0},
        {"type": "color_jitter", "brightness": 0.1, "contrast": 0.2, "p": 0.5},
    ]
    out = build_augmenters_from_config(spec)
    assert len(out) == 2
    assert all(isinstance(a, Augmenter) for a in out)
    assert isinstance(out[0], BEVRandomFlip)
    assert out[0].axis == "horizontal"
    assert out[0].p == 1.0
    assert isinstance(out[1], BEVColorJitter)
    assert out[1].brightness == 0.1
    assert out[1].contrast == 0.2


def test_unknown_type_raises_with_listed_options():
    """An unknown ``type`` raises ``ValueError`` and lists the valid options."""
    with pytest.raises(ValueError, match="unknown augmenter type"):
        build_augmenters_from_config([{"type": "salt_and_pepper"}])


def test_missing_type_key_raises():
    """Each entry must have a ``type`` key — silent skip would hide a config typo."""
    with pytest.raises(ValueError, match="missing 'type'"):
        build_augmenters_from_config([{"axis": "horizontal"}])
