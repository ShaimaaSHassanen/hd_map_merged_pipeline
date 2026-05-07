"""Categorized checkpoint save/load — PR-4's trainable-component contract.

Disk layout (under ``${HD_MAP_CKPT_DIR:-checkpoints}/``):

```
checkpoints/
  backbones/
    ground_2_5d.pt          # latest snapshot
    ground_2_5d.best.pt     # best on tracked metric
    ground_2_5d.json        # metadata sibling for the latest
    ground_2_5d.best.json   # metadata sibling for the best
  heads/
    curbs.pt
    curbs.best.pt
    ...
  fusion/                    (populated by PR-6 onward)
  decoders/                  (populated by PR-7 / Phase 2)
```

Replaces the legacy ``<ckpt_dir>/<branch>/<head>.pt`` shape (which silently lost the
SegFormer backbone fine-tune — the bug PR-4 fixes). The ``.json`` metadata sibling carries
``{step, epoch, metric_name, metric_value, saved_at, git_sha?}`` so a baseline doc can
trace numbers back to the exact checkpoint.

Cold-start: ``load_component`` returns ``False`` (not an error) when the ``.pt`` is
missing. Caller decides per-category fallback (HF-pretrained for backbones, fresh init
for everything else).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import torch
from torch import nn


def _write_metadata(
    json_path: Path,
    *,
    category: str,
    name: str,
    extra: dict[str, Any] | None = None,
) -> None:
    """Write the ``.json`` metadata sibling for a checkpoint.

    Single source of truth for metadata shape — every checkpoint writer (``save_component``,
    ``save_best``) goes through here. Centralising it means new fields (``git_sha``,
    ``model_version``) land in one place rather than two parallel writers.
    """
    meta: dict[str, Any] = {
        "category": category,
        "name": name,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        **(extra or {}),
    }
    json_path.write_text(json.dumps(meta, indent=2))


def save_component(
    module: nn.Module,
    ckpt_dir: str | Path,
    *,
    category: str,
    name: str,
    metadata: dict[str, Any] | None = None,
) -> Path:
    """Write ``module.state_dict()`` to ``<ckpt_dir>/<category>/<name>.pt`` + ``.json`` sibling.

    Returns the ``.pt`` path. Creates the directory tree as needed.
    """
    out = Path(ckpt_dir) / category / f"{name}.pt"
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(module.state_dict(), out)
    _write_metadata(out.with_suffix(".json"), category=category, name=name, extra=metadata)
    return out


def load_component(
    module: nn.Module,
    ckpt_dir: str | Path,
    *,
    category: str,
    name: str,
    strict: bool = False,
) -> bool:
    """Load ``<ckpt_dir>/<category>/<name>.pt`` into ``module``. Returns ``True`` on success.

    Returns ``False`` (no exception) when the file doesn't exist — that's the cold-start
    signal. The caller decides what to do with it (HF-pretrained init for backbones, fresh
    init for everything else; both are typically "do nothing — the module's ``__init__``
    already produced the right weights").
    """
    ckpt = Path(ckpt_dir) / category / f"{name}.pt"
    if not ckpt.exists():
        return False
    state = torch.load(ckpt, map_location="cpu")
    module.load_state_dict(state, strict=strict)
    return True


def save_best(
    module: nn.Module,
    ckpt_dir: str | Path,
    *,
    category: str,
    name: str,
    metric_value: float,
    metric_name: str,
    mode: str = "max",
    metadata: dict[str, Any] | None = None,
) -> bool:
    """Write ``<ckpt_dir>/<category>/<name>.best.pt`` if ``metric_value`` beats the previous best.

    The previous best is read from the ``.best.json`` sibling's ``metric_value`` field. If
    no previous file exists (first call), this writes unconditionally. ``mode="max"`` keeps
    the higher value; ``mode="min"`` keeps the lower (e.g. for loss-tracking).

    Returns ``True`` when a new best was written, ``False`` when the previous best stood.
    """
    if mode not in ("max", "min"):
        raise ValueError(f"mode must be 'max' or 'min'; got {mode!r}")

    best_pt = Path(ckpt_dir) / category / f"{name}.best.pt"
    best_json = best_pt.with_suffix(".json")

    if best_json.exists():
        try:
            prev = json.loads(best_json.read_text())
            prev_value = float(prev.get("metric_value", float("-inf") if mode == "max" else float("inf")))
        except (json.JSONDecodeError, OSError, ValueError):
            prev_value = float("-inf") if mode == "max" else float("inf")
        improved = metric_value > prev_value if mode == "max" else metric_value < prev_value
        if not improved:
            return False

    best_pt.parent.mkdir(parents=True, exist_ok=True)
    torch.save(module.state_dict(), best_pt)
    extra = {
        "metric_name": metric_name,
        "metric_value": float(metric_value),
        "metric_mode": mode,
        **(metadata or {}),
    }
    _write_metadata(best_json, category=category, name=name, extra=extra)
    return True


__all__ = ["load_component", "save_best", "save_component"]
