"""``core.config.load_config`` — composable YAML with ``includes:`` resolution.

Pins the tiny Hydra-subset semantics PR-4 added:

1. A file with no ``includes:`` returns its parsed contents as a plain ``dict``.
2. ``includes: [a.yaml, b.yaml]`` merges left-to-right — later overrides earlier.
3. The including file's own keys override every include.
4. Transitive includes resolve depth-first.
5. Include paths are relative to the *including* file's directory (not the cwd).
6. ``${oc.env:...}`` interpolation resolves at the end.
"""
from __future__ import annotations

import pytest

from core.config import load_config


def _write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)


def test_single_file_no_includes_returns_dict(tmp_path):
    """Plain YAML without ``includes:`` round-trips to a dict of native Python types."""
    p = tmp_path / "cfg.yaml"
    _write(p, "name: alpha\nvalue: 7\n")
    out = load_config(p)
    assert out == {"name": "alpha", "value": 7}


def test_includes_merge_left_to_right(tmp_path):
    """Later includes override earlier ones; the file's own keys override every include."""
    _write(tmp_path / "a.yaml", "shared: from_a\nonly_a: 1\n")
    _write(tmp_path / "b.yaml", "shared: from_b\nonly_b: 2\n")
    _write(
        tmp_path / "top.yaml",
        "includes:\n  - a.yaml\n  - b.yaml\nshared: from_top\nown: 3\n",
    )
    out = load_config(tmp_path / "top.yaml")
    assert out == {
        "only_a": 1,
        "only_b": 2,
        "shared": "from_top",  # top file wins over both includes
        "own": 3,
    }


def test_transitive_includes_resolve_depth_first(tmp_path):
    """``a → b → c`` chain — c's keys land in the final dict (overridden by b/a/top as expected)."""
    _write(tmp_path / "c.yaml", 'from_c: "yes"\nshared: c\n')
    _write(tmp_path / "b.yaml", 'includes:\n  - c.yaml\nfrom_b: "yes"\nshared: b\n')
    _write(tmp_path / "a.yaml", 'includes:\n  - b.yaml\nfrom_a: "yes"\nshared: a\n')
    out = load_config(tmp_path / "a.yaml")
    assert out["from_a"] == "yes"
    assert out["from_b"] == "yes"
    assert out["from_c"] == "yes"
    assert out["shared"] == "a"  # nearest-to-top wins
    assert "includes" not in out


def test_include_paths_resolve_relative_to_including_files_directory(tmp_path):
    """A nested include uses the *including file's* directory as its base, not cwd."""
    sub = tmp_path / "nested"
    _write(sub / "leaf.yaml", "leaf_key: 99\n")
    _write(sub / "mid.yaml", "includes:\n  - leaf.yaml\nmid_key: 5\n")
    _write(tmp_path / "top.yaml", "includes:\n  - nested/mid.yaml\ntop_key: 1\n")
    out = load_config(tmp_path / "top.yaml")
    assert out == {"leaf_key": 99, "mid_key": 5, "top_key": 1}


def test_oc_env_interpolation_resolves(tmp_path, monkeypatch):
    """``${oc.env:NAME}`` reads the env var at resolve time."""
    monkeypatch.setenv("HDMP_TEST_VAR", "from_env")
    p = tmp_path / "cfg.yaml"
    _write(p, 'name: ${oc.env:HDMP_TEST_VAR}\n')
    out = load_config(p)
    assert out["name"] == "from_env"


def test_includes_key_stripped_from_output(tmp_path):
    """The merged dict never carries the ``includes`` key itself — it's purely a directive."""
    _write(tmp_path / "a.yaml", "x: 1\n")
    _write(tmp_path / "top.yaml", "includes: [a.yaml]\ny: 2\n")
    out = load_config(tmp_path / "top.yaml")
    assert "includes" not in out
    assert out == {"x": 1, "y": 2}


def test_non_mapping_top_level_raises(tmp_path):
    """A YAML whose top level is a list / scalar isn't a valid config."""
    p = tmp_path / "list.yaml"
    _write(p, "- 1\n- 2\n")
    with pytest.raises(TypeError, match="must be a mapping"):
        load_config(p)
