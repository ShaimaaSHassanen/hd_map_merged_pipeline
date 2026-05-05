"""Path helpers — resolve dataset roots from env vars / configs."""
from __future__ import annotations

import os
from pathlib import Path


def resolve_dataset_root(config_root: str | Path | None, env_var: str | None = None) -> Path:
    """Pick a dataset root from (in order): explicit config value, env var, error.

    Useful for scripts that accept ``--data-root`` but fall back to ``$HD_MAP_DATASET_ROOT``.
    """
    if config_root:
        return Path(config_root).expanduser().resolve()
    if env_var:
        env = os.environ.get(env_var)
        if env:
            return Path(env).expanduser().resolve()
    raise ValueError(
        f"No dataset root provided. Pass --data-root or set {env_var or '$HD_MAP_DATASET_ROOT'}."
    )


__all__ = ["resolve_dataset_root"]
