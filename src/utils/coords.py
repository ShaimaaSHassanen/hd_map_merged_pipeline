"""Tiny helpers for ad-hoc coordinate conversions outside the dataset adapters.

For per-sample / per-tile projection use ``loaders.coords.CRSConverter``. This module is for
one-off cases (logs, scripts, debug prints).
"""
from __future__ import annotations

import utm


def latlon_to_utm(lat: float, lon: float) -> tuple[float, float, int, str]:
    """Project a single ``(lat, lon)`` to UTM. Returns ``(easting, northing, zone, hemisphere)``."""
    easting, northing, zone, letter = utm.from_latlon(lat, lon)
    hemisphere = "N" if letter >= "N" else "S"
    return float(easting), float(northing), int(zone), hemisphere


__all__ = ["latlon_to_utm"]
