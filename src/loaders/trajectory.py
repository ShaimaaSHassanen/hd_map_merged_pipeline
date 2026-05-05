"""Trajectory readers for Trajectories/<run>/<run>.json.

A trajectory is the dense pose stream for one recording run, used by samplers that want a denser
pose grid than the per-split sample list provides (e.g. for pre-rendering BEVs along a route).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Pose:
    """A single localized pose. ``yaw_deg`` is in degrees clockwise from north."""

    sample_id: int
    run_name: str
    lat: float
    lon: float
    alt: float
    yaw_deg: float
    x_utm: float
    y_utm: float


def read_trajectory(traj_path: Path | str) -> list[Pose]:
    """Read a single Trajectories/<run>/<run>.json file."""
    path = Path(traj_path)
    if path.is_dir():
        # passed the run dir; pick up the file inside
        candidates = list(path.glob("*.json"))
        if not candidates:
            raise FileNotFoundError(f"No trajectory JSON in {path}")
        path = candidates[0]
    run_name = path.stem
    with path.open("r", encoding="utf-8") as fp:
        raw = json.load(fp)
    return [_pose_from_entry(entry, run_name) for entry in raw]


def _pose_from_entry(entry: dict, run_name: str) -> Pose:
    loc = entry.get("loc_data", entry)
    return Pose(
        sample_id=int(entry.get("ID", entry.get("id", 0))),
        run_name=str(entry.get("run_name", run_name)),
        lat=float(loc["Latitude_deg"]),
        lon=float(loc["Longitude_deg"]),
        alt=float(loc.get("Altitude_m", 0.0)),
        yaw_deg=float(loc["Yaw_deg"]),
        x_utm=float(loc["X_m"]),
        y_utm=float(loc["Y_m"]),
    )


__all__ = ["Pose", "read_trajectory"]
