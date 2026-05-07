"""Tests for ``core.config.as_bool`` — the YAML config-value coercer.

The helper exists because OmegaConf's ``${oc.env:...}`` interpolation always returns strings,
and Python's ``bool('false')`` is ``True``. We need explicit truthy / falsy spelling parsing
so a ``HD_MAP_MIXED_PRECISION=false`` env var doesn't silently become ``True``.

PR-4 lifted the helper from `scripts/train_ground.py` (where it was duplicated into
`train_aerial.py`) up to `core.config` so every train script uses one copy.
"""
from __future__ import annotations

import pytest

from core.config import as_bool


def test_as_bool_recognized_strings_and_native_values():
    """All documented spellings parse correctly; native ``bool`` round-trips."""
    for v in ("true", "TRUE", "True", "1", "yes", "on"):
        assert as_bool(v) is True, f"truthy spelling {v!r} failed"
    for v in ("false", "FALSE", "0", "no", "off", ""):
        assert as_bool(v) is False, f"falsy spelling {v!r} failed"
    assert as_bool(True) is True
    assert as_bool(False) is False


def test_as_bool_unrecognized_string_raises():
    """``bool('false')`` was the silent bug — anything ambiguous must raise, never default."""
    with pytest.raises(ValueError):
        as_bool("maybe")
