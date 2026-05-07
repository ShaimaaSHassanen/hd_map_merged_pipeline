"""Composable YAML config loader with ``includes:`` resolution.

The pipeline's configs are split across small, focused files (one component per file).
Top-level configs (``configs/branches/ground.yaml``, ``scripts/train_ground.py``'s effective
training config, ``configs/pipeline.yaml``) compose them via an ``includes:`` block.

Composition rules (mirrors deep ``OmegaConf.merge`` semantics):

1. ``includes:`` is a list of paths relative to the config's directory (or absolute).
   Each is loaded recursively (transitive ``includes`` resolved depth-first).
2. Files are merged in order — later includes override earlier ones, and the file's own
   keys override every include.
3. The ``includes:`` key is stripped from the merged result before returning.
4. Every config is resolved with ``OmegaConf.to_container(resolve=True)`` so
   ``${oc.env:...}`` interpolations fire.

This is a ~50-line subset of Hydra's composition — by design. The pipeline doesn't need
overrides-from-CLI, sweeps, multi-run, or schemas; it just needs "merge a few YAMLs in
order without copy-pasting trainer defaults".
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from omegaconf import DictConfig, OmegaConf


def load_config(path: str | Path) -> dict[str, Any]:
    """Load a YAML config, recursively resolving ``includes:`` and returning a plain ``dict``.

    Each value in ``includes`` is treated as a path relative to the *including* file's
    directory (or absolute). Loaded files are merged left-to-right via
    :func:`OmegaConf.merge`; the including file's keys override every include. The
    ``includes`` key itself is stripped from the final dict. ``${oc.env:...}`` and other
    interpolations resolve at the end.

    Cycles raise ``RecursionError`` (Python's default depth limit) — ``includes:`` graphs
    should be acyclic by construction.
    """
    return OmegaConf.to_container(_load_merged(Path(path)), resolve=True)


def _load_merged(path: Path) -> DictConfig:
    """Internal: returns the merged ``DictConfig`` for ``path`` (with ``includes`` stripped)."""
    raw = OmegaConf.load(path)
    if not isinstance(raw, DictConfig):
        raise TypeError(f"top-level YAML at {path} must be a mapping; got {type(raw).__name__}")

    include_paths = raw.pop("includes", None)
    if include_paths is None:
        return raw

    if not isinstance(include_paths, (list, tuple)) and not OmegaConf.is_list(include_paths):
        raise TypeError(
            f"{path}: `includes:` must be a list of paths; got {type(include_paths).__name__}"
        )

    base_dir = path.parent
    merged = OmegaConf.create({})
    for inc in include_paths:
        inc_path = Path(inc)
        if not inc_path.is_absolute():
            inc_path = (base_dir / inc_path).resolve()
        merged = OmegaConf.merge(merged, _load_merged(inc_path))
    return OmegaConf.merge(merged, raw)


def as_bool(v: object) -> bool:
    """Coerce a config value (typically from ``${oc.env:...}`` interpolation) to ``bool``.

    Native ``bool`` passes through. Strings — which is what every ``oc.env`` interpolation
    produces — are matched case-insensitively against truthy / falsy spellings.
    ``bool("false")`` is ``True`` in Python, which would silently flip the intended setting;
    this helper is the project's defense against that footgun. ``int`` and ``float`` follow
    Python's standard truthiness rules.
    """
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "1", "yes", "on"):
            return True
        if s in ("false", "0", "no", "off", ""):
            return False
        raise ValueError(f"can't coerce {v!r} to bool")
    return bool(v)


__all__ = ["as_bool", "load_config"]
