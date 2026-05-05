"""Checkpoint save/load utilities — per-head ``.pt`` files under ``<ckpt_dir>/<branch>/``."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import torch
from torch import nn


def save_checkpoint(module: nn.Module, ckpt_dir: Path, branch: str, head: str, metadata: dict | None = None) -> Path:
    out = Path(ckpt_dir) / branch / f"{head}.pt"
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(module.state_dict(), out)
    meta = {
        "branch": branch,
        "head": head,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        **(metadata or {}),
    }
    out.with_suffix(".json").write_text(json.dumps(meta, indent=2))
    return out


def load_checkpoint(module: nn.Module, ckpt_dir: Path, branch: str, head: str, strict: bool = True) -> Path | None:
    ckpt = Path(ckpt_dir) / branch / f"{head}.pt"
    if not ckpt.exists():
        return None
    state = torch.load(ckpt, map_location="cpu")
    module.load_state_dict(state, strict=strict)
    return ckpt


__all__ = ["load_checkpoint", "save_checkpoint"]
