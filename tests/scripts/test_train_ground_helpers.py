"""Tests for the ``_as_bool`` config-coercer in ``scripts/train_ground.py``.

The helper exists because OmegaConf's ``${oc.env:...}`` interpolation always returns strings,
and Python's ``bool('false')`` is ``True``. We need explicit truthy / falsy spelling parsing.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "train_ground.py"


def _load_script_module():
    """Load ``scripts/train_ground.py`` as an isolated module so we can hit ``_as_bool`` directly."""
    import sys

    scripts_dir = _SCRIPT_PATH.parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    spec = importlib.util.spec_from_file_location("hdmp_train_ground", _SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_as_bool_recognized_strings_and_native_values():
    """All documented spellings parse correctly; native ``bool`` round-trips."""
    mod = _load_script_module()
    for v in ("true", "TRUE", "True", "1", "yes", "on"):
        assert mod._as_bool(v) is True, f"truthy spelling {v!r} failed"
    for v in ("false", "FALSE", "0", "no", "off", ""):
        assert mod._as_bool(v) is False, f"falsy spelling {v!r} failed"
    assert mod._as_bool(True) is True
    assert mod._as_bool(False) is False


def test_as_bool_unrecognized_string_raises():
    """``bool('false')`` was the silent bug — anything ambiguous must raise, never default."""
    mod = _load_script_module()
    with pytest.raises(ValueError):
        mod._as_bool("maybe")
