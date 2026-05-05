"""Trajectory readers for ``Trajectories/<run>/<run>.json``.

A trajectory is the dense pose stream for one recording run, used by samplers that want a
denser pose grid than the per-split sample list provides (e.g. for pre-rendering BEVs along a
route). Returns the same ``SamplePose`` type the split readers do — trajectory entries
typically don't have a ``bev_path``, so it'll be ``None``.
"""
from __future__ import annotations

import json
from pathlib import Path

from loaders.split_index import SamplePose, pose_from_loc_data


def read_trajectory(traj_path: Path | str) -> list[SamplePose]:
    """Read a single Trajectories/<run>/<run>.json file."""
    path = Path(traj_path)
    if path.is_dir():
        candidates = list(path.glob("*.json"))
        if not candidates:
            raise FileNotFoundError(f"No trajectory JSON in {path}")
        path = candidates[0]
    run_name = path.stem
    with path.open("r", encoding="utf-8") as fp:
        raw = json.load(fp)
    return [pose_from_loc_data(entry, default_run_name=run_name) for entry in raw]


__all__ = ["read_trajectory"]
