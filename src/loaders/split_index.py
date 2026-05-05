"""Reader for Dataset/{train,val,test}.json (3DHD) and samples.json (production).

Both formats share the same per-sample schema:

    {ID, run_name, loc_data: {Latitude_deg, Longitude_deg, Altitude_m, Yaw_deg, X_m, Y_m},
     bev_path?}

The same schema also describes per-trajectory pose entries in ``Trajectories/<run>/<run>.json``;
``loaders.trajectory`` reuses the helpers here.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Split = Literal["train", "val", "test"]


@dataclass(frozen=True)
class SamplePose:
    """A single localized pose entry from a split JSON, samples.json, or a trajectory file.

    ``yaw_deg`` is in degrees clockwise from north. ``bev_path`` is None for poses that come
    from per-trajectory streams (no pre-rendered BEV) and may be None for split entries too.
    """

    sample_id: int
    run_name: str
    lat: float
    lon: float
    alt: float
    yaw_deg: float
    x_utm: float
    y_utm: float
    bev_path: str | None = None  # relative to dataset root; None means "not pre-rendered"

    @property
    def key(self) -> str:
        """Stable identifier used in MapElement.source.sample_id and review queue keys."""
        return f"{self.run_name}/{self.sample_id:06d}"


def pose_from_loc_data(entry: dict, default_run_name: str | None = None) -> SamplePose:
    """Build a ``SamplePose`` from a JSON entry of the shared schema.

    ``entry`` is a dict with ``ID`` / ``id``, ``run_name`` (optional — falls back to
    ``default_run_name``), ``loc_data`` (or fields at the top level for legacy trajectory
    files), and an optional ``bev_path``. Used by both this module and ``loaders.trajectory``.
    """
    loc = entry.get("loc_data", entry)
    run_name = entry.get("run_name", default_run_name)
    if run_name is None:
        raise KeyError(
            f"pose entry missing 'run_name' and no default_run_name provided; got keys {sorted(entry)}"
        )
    return SamplePose(
        sample_id=int(entry.get("ID", entry.get("id", 0))),
        run_name=str(run_name),
        lat=float(loc["Latitude_deg"]),
        lon=float(loc["Longitude_deg"]),
        alt=float(loc.get("Altitude_m", 0.0)),
        yaw_deg=float(loc["Yaw_deg"]),
        x_utm=float(loc["X_m"]),
        y_utm=float(loc["Y_m"]),
        bev_path=entry.get("bev_path"),
    )


def read_split(dataset_root: Path | str, split: Split) -> list[SamplePose]:
    """Read Dataset/<split>.json from a 3DHD-format dataset root."""
    return _read_json_file(Path(dataset_root) / "Dataset" / f"{split}.json")


def read_production_samples(dataset_root: Path | str) -> list[SamplePose]:
    """Read samples.json from a production-format dataset root."""
    return _read_json_file(Path(dataset_root) / "samples.json")


def _read_json_file(path: Path) -> list[SamplePose]:
    with path.open("r", encoding="utf-8") as fp:
        raw = json.load(fp)
    return [pose_from_loc_data(entry) for entry in raw]


__all__ = ["SamplePose", "Split", "pose_from_loc_data", "read_production_samples", "read_split"]
