"""Coordinate-system helpers — wraps pyproj for source-CRS → working-CRS conversion.

Different captures live in different frames:
- 3DHD CityScenes: planar UTM32N (``EPSG:32632``) — Hamburg
- Production captures (e.g. Qatar): often raw lat/lon/alt (``EPSG:4326``) or UTM39N (``EPSG:32639``)

The pipeline operates internally in a metric planar frame, never in geographic lat/lon (BEV /
voxelization / VRF crops all need meters). The dataset adapter declares the source CRS and a
target "working" CRS in its config; this module owns the conversion.

Common working CRS choices:
- ``EPSG:32632`` — UTM Zone 32N (Hamburg)
- ``EPSG:32639`` — UTM Zone 39N (Qatar)
- ``EPSG:25832`` — ETRS89 / UTM Zone 32N (more accurate over Europe than WGS-based UTM)

Use ``CRSConverter.identity()`` when source == working (no projection applied).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np


@dataclass(frozen=True)
class CRSConverter:
    """Convert ``(x, y)`` between two coordinate reference systems via pyproj.

    Construction is cheap; the underlying ``Transformer`` is built lazily on first use so tests
    that don't need pyproj don't pay the cost.
    """

    source: str
    target: str

    @classmethod
    def identity(cls, crs: str) -> CRSConverter:
        return cls(source=crs, target=crs)

    @property
    def is_identity(self) -> bool:
        return self.source == self.target

    @cached_property
    def _transformer(self):
        # Lazy pyproj import keeps tests of pure schemas fast and free of optional deps.
        from pyproj import Transformer

        return Transformer.from_crs(self.source, self.target, always_xy=True)

    def transform_xy(self, x: np.ndarray | float, y: np.ndarray | float) -> tuple[np.ndarray, np.ndarray]:
        """Project arrays of x, y. Always returns numpy arrays of float64.

        For lat/lon → UTM, pass longitude as ``x`` and latitude as ``y`` (always_xy=True).
        """
        if self.is_identity:
            return np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
        x_arr = np.atleast_1d(np.asarray(x, dtype=np.float64))
        y_arr = np.atleast_1d(np.asarray(y, dtype=np.float64))
        x_out, y_out = self._transformer.transform(x_arr, y_arr)
        return np.asarray(x_out, dtype=np.float64), np.asarray(y_out, dtype=np.float64)


__all__ = ["CRSConverter"]
