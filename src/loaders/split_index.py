"""Reader for Dataset/{train,val,test}.json (3DHD) and samples.json (production).

Both formats share the same per-sample schema: ``{ID, run_name, loc_data:{Latitude_deg,
Longitude_deg, Altitude_m, Yaw_deg, X_m, Y_m}, bev_path?}``. We normalize them into a single
``SamplePose`` type for downstream use.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Split = Literal["train", "val", "test"]


@dataclass(frozen=True)
class SamplePose:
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


def read_split(dataset_root: Path | str, split: Split) -> list[SamplePose]:
    """Read Dataset/<split>.json from a 3DHD-format dataset root."""
    return _read_json_file(Path(dataset_root) / "Dataset" / f"{split}.json")


def read_production_samples(dataset_root: Path | str) -> list[SamplePose]:
    """Read samples.json from a production-format dataset root."""
    return _read_json_file(Path(dataset_root) / "samples.json")


def _read_json_file(path: Path) -> list[SamplePose]:
    with path.open("r", encoding="utf-8") as fp:
        raw = json.load(fp)
    return [_pose_from_entry(entry) for entry in raw]


def _pose_from_entry(entry: dict) -> SamplePose:
    loc = entry["loc_data"]
    return SamplePose(
        sample_id=int(entry["ID"]),
        run_name=str(entry["run_name"]),
        lat=float(loc["Latitude_deg"]),
        lon=float(loc["Longitude_deg"]),
        alt=float(loc.get("Altitude_m", 0.0)),
        yaw_deg=float(loc["Yaw_deg"]),
        x_utm=float(loc["X_m"]),
        y_utm=float(loc["Y_m"]),
        bev_path=entry.get("bev_path"),
    )


__all__ = ["SamplePose", "Split", "read_production_samples", "read_split"]
