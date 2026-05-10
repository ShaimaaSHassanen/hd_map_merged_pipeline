"""``TileGrid`` — coordinate arithmetic + tile selection.

Pins the load-bearing properties:
- Origin snaps to a multiple of tile_size_m (cross-run reproducibility — same UTM area
  always lands on the same tile boundaries regardless of the queried extent).
- ``tiles_touching_extent`` includes neighbours via the halo (a sample on the boundary
  contributes to both its own tile AND the neighbour the halo touches).
- ``utm_to_tile_pixel`` and ``tile_pixel_to_utm`` round-trip without precision loss.
"""
from __future__ import annotations

import numpy as np

from aggregation.tile_grid import TileGrid, TileIndex


def test_from_utm_extent_snaps_origin_to_tile_aligned_grid():
    """Origin lands on a multiple of tile_size_m so adjacent runs over the same area
    produce the same tile boundaries — cross-run reproducibility for the cross-tile stitcher.
    """
    grid = TileGrid.from_utm_extent(
        x_min=564_037.5, y_min=5_934_022.0, x_max=564_240.0, y_max=5_934_180.0,
        tile_size_m=100.0, halo_m=10.0, resolution_m=0.05,
    )
    assert grid.origin_x % 100.0 == 0.0, "origin_x must be a multiple of tile_size_m"
    assert grid.origin_y % 100.0 == 0.0, "origin_y must be a multiple of tile_size_m"
    # Origin floors below the requested min — never above (that would lose data).
    assert grid.origin_x <= 564_037.5
    assert grid.origin_y <= 5_934_022.0


def test_from_utm_extent_covers_requested_box():
    grid = TileGrid.from_utm_extent(
        x_min=0.0, y_min=0.0, x_max=250.0, y_max=150.0,
        tile_size_m=100.0,
    )
    # 250m wide → 3 tiles (0-100, 100-200, 200-300); 150m tall → 2 tiles.
    assert grid.nx == 3 and grid.ny == 2
    assert grid.origin_x == 0.0 and grid.origin_y == 0.0


def test_processing_size_includes_halo_on_both_sides():
    grid = TileGrid(origin_x=0.0, origin_y=0.0, nx=1, ny=1, tile_size_m=100.0, halo_m=10.0, resolution_m=0.05)
    assert grid.tile_size_px() == 2000        # 100 m / 0.05 m/px
    assert grid.halo_px() == 200               # 10 m / 0.05 m/px
    assert grid.processing_size_px() == 2400  # 2000 + 2*200


def test_tiles_touching_extent_includes_halo_neighbours():
    """A box that JUST barely overlaps the halo of an adjacent tile must include that tile."""
    grid = TileGrid(origin_x=0.0, origin_y=0.0, nx=3, ny=1, tile_size_m=100.0, halo_m=10.0)
    # Box centered at x=99 (in tile 0's core but within tile 1's halo since halo is ±10m).
    tiles = list(grid.tiles_touching_extent(x_min=98.0, y_min=50.0, x_max=99.0, y_max=51.0))
    tile_xs = sorted(t.tile_x for t in tiles)
    assert tile_xs == [0, 1], f"expected tiles 0 AND 1 (halo-overlap), got {tile_xs}"


def test_tiles_touching_extent_skips_distant_tiles():
    grid = TileGrid(origin_x=0.0, origin_y=0.0, nx=5, ny=5, tile_size_m=100.0, halo_m=10.0)
    tiles = list(grid.tiles_touching_extent(x_min=50.0, y_min=50.0, x_max=51.0, y_max=51.0))
    assert tiles == [TileIndex(0, 0)], f"only tile (0,0) should match, got {tiles}"


def test_utm_to_tile_pixel_and_back_round_trips():
    """Pixel-coord round-trip validates the arithmetic for both projection directions."""
    grid = TileGrid(origin_x=0.0, origin_y=0.0, nx=1, ny=1, tile_size_m=100.0, halo_m=10.0, resolution_m=0.05)
    tile = TileIndex(0, 0)
    utm = np.array([[10.0, 20.0], [50.0, 75.0], [99.5, 99.5]], dtype=np.float64)
    pixel = grid.utm_to_tile_pixel(tile, utm)
    utm_round = grid.tile_pixel_to_utm(tile, pixel)
    np.testing.assert_allclose(utm, utm_round, atol=1e-9, err_msg="round-trip lost precision")


def test_utm_to_tile_pixel_origin_lands_at_halo_offset():
    """The tile's processing region starts at (core_origin_x - halo_m, core_origin_y - halo_m)
    in UTM space, so UTM = (0, 0) for a tile with core origin (0, 0) and halo 10m
    should land at pixel (200, processing_size - 200) (halo offset on both axes).
    """
    grid = TileGrid(origin_x=0.0, origin_y=0.0, nx=1, ny=1, tile_size_m=100.0, halo_m=10.0, resolution_m=0.05)
    tile = TileIndex(0, 0)
    pixel = grid.utm_to_tile_pixel(tile, np.array([[0.0, 0.0]]))
    halo_px = grid.halo_px()
    P = grid.processing_size_px()
    assert pixel[0, 0] == halo_px, f"col offset should equal halo_px ({halo_px}), got {pixel[0, 0]}"
    # rows are inverted (south-up convention)
    assert pixel[0, 1] == P - halo_px, f"row offset should equal P - halo_px ({P - halo_px}), got {pixel[0, 1]}"
