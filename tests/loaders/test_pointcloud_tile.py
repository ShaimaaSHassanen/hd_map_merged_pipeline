"""Round-trip the .bin format on a tiny synthetic tile."""
from pathlib import Path

import numpy as np
import pytest

from loaders.pointcloud_tile import BinTileSpec, read_tile, write_tile


def test_roundtrip(tmp_path: Path):
    spec = BinTileSpec.three_dhd()
    x = np.array([500_000.123, 500_001.456, 500_002.789], dtype=np.float64)
    y = np.array([5_000_000.001, 5_000_000.500, 5_000_000.999], dtype=np.float64)
    z = np.array([10.0, 11.5, 12.25], dtype=np.float64)
    intensity = np.array([0.0, 0.5, 1.0], dtype=np.float32)
    is_ground = np.array([True, False, True], dtype=bool)

    out = tmp_path / "HH_TEST.bin"
    write_tile(out, x, y, z, intensity, is_ground, spec=spec)
    data = read_tile(out, spec=spec)

    np.testing.assert_allclose(data["x"], x, atol=1e-3)
    np.testing.assert_allclose(data["y"], y, atol=1e-3)
    np.testing.assert_allclose(data["z"], z, atol=1e-3)
    np.testing.assert_allclose(data["intensity"], intensity, atol=2e-5)
    np.testing.assert_array_equal(data["is_ground"], is_ground)


def test_utm_zone_helper():
    spec = BinTileSpec.utm_zone(39, "N")
    assert spec.crs == "EPSG:32639"


def test_utm_zone_validation():
    with pytest.raises(ValueError):
        BinTileSpec.utm_zone(99)
