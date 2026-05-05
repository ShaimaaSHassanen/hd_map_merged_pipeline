"""Native reader for HD_PointCloud_Tiles/HH_NNN.bin tiles.

On-disk layout (structure-of-arrays, all little-endian):
- Header: 1x uint32 = num_points
- Then five arrays of length num_points, in order:
    x: int32         (scaled / offset → planar x)
    y: int32         (scaled / offset → planar y)
    z: int32         (scaled         → planar z)
    intensity: uint16 (÷ 2**16 → [0, 1])
    is_ground: uint8

The scale and offsets are dataset-specific. 3DHD uses ``BinTileSpec.three_dhd()`` (UTM32N, Hamburg)
which matches the ``500_000 / 5_000_000`` UTM "false-easting / false-northing" trick. Production
data captured in a different UTM zone (e.g. Qatar = UTM39N) only changes the offsets — the
binary layout is identical. For lat/lon-native captures see ``io.coords`` for projection helpers.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class BinTileSpec:
    """Parameters describing how int32 tile values map to planar metric coordinates.

    ``planar_x = x_int / scale + offset_x`` (etc). Choose the spec to match the dataset; the
    binary file format itself is invariant. ``crs`` is informational metadata used by exporters
    that need to know which zone they're in; the reader itself is CRS-agnostic.
    """

    scale: float = 1000.0
    offset_x: float = 500_000.0
    offset_y: float = 5_000_000.0
    offset_z: float = 0.0
    crs: str = "EPSG:32632"  # UTM32N — matches 3DHD CityScenes (Hamburg)

    @classmethod
    def three_dhd(cls) -> BinTileSpec:
        """3DHD CityScenes default — UTM32N (EPSG:32632), Hamburg, Germany."""
        return cls()

    @classmethod
    def utm_zone(cls, zone: int, hemisphere: str = "N") -> BinTileSpec:
        """UTM zone with standard false-easting/false-northing.

        ``zone`` 1-60. ``hemisphere`` is ``"N"`` (false-northing 0 → offset_y 0) or ``"S"``
        (false-northing 10_000_000 — but tile offsets are typically chosen so points fit in int32).
        For Qatar production data in UTM39N, use ``BinTileSpec.utm_zone(39, "N")``.
        """
        if not 1 <= zone <= 60:
            raise ValueError(f"UTM zone must be 1-60; got {zone}")
        epsg = (32600 if hemisphere.upper() == "N" else 32700) + zone
        # The 500_000 / 5_000_000 offsets are 3DHD's choice for compact int32 storage in
        # northern Hamburg. Other captures should pick offsets near their data centroid; the
        # default below is a reasonable starting point that the data publisher can override.
        return cls(scale=1000.0, offset_x=500_000.0, offset_y=5_000_000.0, crs=f"EPSG:{epsg}")


# Default spec preserves 3DHD behavior for callers that don't pass one.
DEFAULT_SPEC = BinTileSpec.three_dhd()


def read_tile(path: Path | str, spec: BinTileSpec = DEFAULT_SPEC) -> dict[str, np.ndarray]:
    """Read a single .bin tile and return a dict of unscaled arrays.

    Returns keys: ``x, y, z`` (float64 in ``spec.crs``), ``intensity`` (float32 in [0, 1]),
    ``is_ground`` (bool). All arrays have the same length.
    """
    path = Path(path)
    with path.open("rb") as fp:
        n = int(np.fromfile(fp, count=1, dtype="<u4")[0])
        x_i = np.fromfile(fp, count=n, dtype="<i4")
        y_i = np.fromfile(fp, count=n, dtype="<i4")
        z_i = np.fromfile(fp, count=n, dtype="<i4")
        intensity_u16 = np.fromfile(fp, count=n, dtype="<u2")
        is_ground_u8 = np.fromfile(fp, count=n, dtype="u1")

    if any(arr.shape[0] != n for arr in (x_i, y_i, z_i, intensity_u16, is_ground_u8)):
        raise ValueError(f"Truncated tile at {path}: expected {n} points per field")

    return {
        "x": x_i.astype(np.float64) / spec.scale + spec.offset_x,
        "y": y_i.astype(np.float64) / spec.scale + spec.offset_y,
        "z": z_i.astype(np.float64) / spec.scale + spec.offset_z,
        "intensity": intensity_u16.astype(np.float32) / np.float32(2**16),
        "is_ground": is_ground_u8.astype(bool),
    }


def write_tile(
    path: Path | str,
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    intensity: np.ndarray,
    is_ground: np.ndarray,
    spec: BinTileSpec = DEFAULT_SPEC,
) -> None:
    """Write a tile in the same SoA format. Mirrors ``read_tile`` for round-tripping."""
    path = Path(path)
    n = len(x)
    if any(len(arr) != n for arr in (y, z, intensity, is_ground)):
        raise ValueError("All arrays must have the same length")
    x_i = np.round((np.asarray(x, dtype=np.float64) - spec.offset_x) * spec.scale).astype("<i4")
    y_i = np.round((np.asarray(y, dtype=np.float64) - spec.offset_y) * spec.scale).astype("<i4")
    z_i = np.round((np.asarray(z, dtype=np.float64) - spec.offset_z) * spec.scale).astype("<i4")
    intensity_u16 = np.clip(np.asarray(intensity, dtype=np.float64) * 2**16, 0, 2**16 - 1).astype("<u2")
    is_ground_u8 = np.asarray(is_ground, dtype=bool).astype("u1")

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fp:
        np.array([n], dtype="<u4").tofile(fp)
        x_i.tofile(fp)
        y_i.tofile(fp)
        z_i.tofile(fp)
        intensity_u16.tofile(fp)
        is_ground_u8.tofile(fp)


__all__ = ["BinTileSpec", "DEFAULT_SPEC", "read_tile", "write_tile"]
