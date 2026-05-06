"""Tests for the ``.env`` auto-loader in ``scripts/_bootstrap.py``.

The bootstrap file lives outside the importable ``src/`` tree, so we load it from disk via
``importlib`` once per test, then drive its ``_load_dotenv`` against a tmp ``.env`` by
monkeypatching ``_REPO_ROOT``.

Coverage:
- value loaded from a tmp ``.env``
- pre-existing env var is NOT overridden
- missing ``.env`` is a no-op
- fallback parser path (KEY=VALUE strip) when ``python-dotenv`` is unavailable
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_BOOTSTRAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "_bootstrap.py"


def _load_bootstrap_module():
    """Load ``scripts/_bootstrap.py`` as an isolated module so each test gets a fresh copy."""
    spec = importlib.util.spec_from_file_location("hdmp_test_bootstrap", _BOOTSTRAP_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_loads_var_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.delenv("HDMP_TEST_KEY", raising=False)
    (tmp_path / ".env").write_text("HDMP_TEST_KEY=hello\n", encoding="utf-8")

    boot = _load_bootstrap_module()
    monkeypatch.setattr(boot, "_REPO_ROOT", tmp_path)
    boot._load_dotenv()

    import os
    assert os.environ["HDMP_TEST_KEY"] == "hello"


def test_does_not_override_existing_env_var(tmp_path, monkeypatch):
    monkeypatch.setenv("HDMP_TEST_KEY", "preset")
    (tmp_path / ".env").write_text("HDMP_TEST_KEY=fromfile\n", encoding="utf-8")

    boot = _load_bootstrap_module()
    monkeypatch.setattr(boot, "_REPO_ROOT", tmp_path)
    boot._load_dotenv()

    import os
    assert os.environ["HDMP_TEST_KEY"] == "preset"


def test_missing_dotenv_is_noop(tmp_path, monkeypatch):
    monkeypatch.delenv("HDMP_TEST_KEY", raising=False)
    boot = _load_bootstrap_module()
    monkeypatch.setattr(boot, "_REPO_ROOT", tmp_path)
    boot._load_dotenv()  # must not raise

    import os
    assert "HDMP_TEST_KEY" not in os.environ


def test_sets_pytorch_cuda_alloc_conf(monkeypatch):
    """The bootstrap unconditionally sets ``PYTORCH_CUDA_ALLOC_CONF`` (allocator hint).

    Uses ``setdefault`` so a pre-existing user value wins; the loaded module simply ensures
    the variable is *present* with the expected default after import.
    """
    monkeypatch.delenv("PYTORCH_CUDA_ALLOC_CONF", raising=False)
    _load_bootstrap_module()

    import os
    assert os.environ["PYTORCH_CUDA_ALLOC_CONF"] == "expandable_segments:True"


def test_fallback_parser_runs_when_python_dotenv_missing(tmp_path, monkeypatch):
    """If ``python-dotenv`` cannot be imported, the bootstrap falls back to its own parser."""
    monkeypatch.delenv("HDMP_TEST_FB_A", raising=False)
    monkeypatch.delenv("HDMP_TEST_FB_B", raising=False)
    (tmp_path / ".env").write_text(
        "# comment line\n"
        "\n"
        "HDMP_TEST_FB_A=alpha\n"
        "HDMP_TEST_FB_B=\"beta with spaces\"\n",
        encoding="utf-8",
    )

    boot = _load_bootstrap_module()
    monkeypatch.setattr(boot, "_REPO_ROOT", tmp_path)
    monkeypatch.setitem(sys.modules, "dotenv", None)  # forces ImportError on `from dotenv import ...`

    boot._load_dotenv()

    import os
    assert os.environ["HDMP_TEST_FB_A"] == "alpha"
    assert os.environ["HDMP_TEST_FB_B"] == "beta with spaces"
