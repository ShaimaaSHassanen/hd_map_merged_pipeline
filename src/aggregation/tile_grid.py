"""UTM tile grid + tile-extent arithmetic for offline raster aggregation.

A ``TileGrid`` partitions a UTM bounding box into a regular grid of square tiles. Each
tile owns a "core" region (its exclusive output area) plus a "halo" extension on all
four sides (overlap region with neighbours, used by the cross-tile stitcher to find
polyline endpoints that need merging).

Indexing uses integer ``(tile_x, tile_y)`` coords where ``(0, 0)`` is the south-west-most
tile. Conversion between UTM coords and pixel coords inside a tile uses the same
``BEV_RESOLUTION_M = 0.05`` (5 cm/px) as the input BEV — no precision loss vs the model
output.

Memory model: at full resolution (5 cm/px, 17 classes), one 100 m core + 10 m halo tile
is ``120 m × 120 m × 17 × 4 bytes ≈ 235 MB``. Active tiles in memory should be capped
by the runner; the typical pattern is "process all samples touching tile (i, j), flush
the resulting raster + extracted polylines, drop from RAM".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import numpy as np

from loaders.bev_image import BEV_RESOLUTION_M


# Match the input BEV resolution so projecting per-sample masks into the global grid
# loses no precision. Imported, not redeclared, so a future BEV-resolution change
# propagates everywhere.
DEFAULT_TILE_RESOLUTION_M: float = BEV_RESOLUTION_M  # 5 cm / pixel
DEFAULT_TILE_SIZE_M: float = 100.0       # 100 m × 100 m core
DEFAULT_HALO_M: float = 10.0             # 10 m overlap on each side for cross-tile stitching


@dataclass(frozen=True)
class TileIndex:
    """Integer ``(tile_x, tile_y)`` index of a tile within a :class:`TileGrid`.

    ``(0, 0)`` is the south-west-most tile (smallest x_utm, smallest y_utm). Tiles to
    the east have higher ``tile_x``; tiles to the north have higher ``tile_y``.
    """

    tile_x: int
    tile_y: int


@dataclass(frozen=True)
class TileGrid:
    """Regular UTM tile grid.

    The grid spans the rectangle ``[origin_x, origin_x + nx * tile_size_m] ×
    [origin_y, origin_y + ny * tile_size_m]``. The output map covers exactly this
    rectangle; the halo regions extend each tile's processing area beyond its core
    boundary but don't enlarge the grid as a whole.
    """

    origin_x: float
    origin_y: float
    nx: int
    ny: int
    tile_size_m: float = DEFAULT_TILE_SIZE_M
    halo_m: float = DEFAULT_HALO_M
    resolution_m: float = DEFAULT_TILE_RESOLUTION_M

    @classmethod
    def from_utm_extent(
        cls,
        x_min: float,
        y_min: float,
        x_max: float,
        y_max: float,
        *,
        tile_size_m: float = DEFAULT_TILE_SIZE_M,
        halo_m: float = DEFAULT_HALO_M,
        resolution_m: float = DEFAULT_TILE_RESOLUTION_M,
    ) -> "TileGrid":
        """Build a grid that covers the given UTM bounding box, snapped to a tile-aligned
        origin. Tile count rounds UP so the last column / row may extend past
        ``x_max`` / ``y_max`` — the caller's responsibility to clip output to the original
        extent if it matters.
        """
        if x_max < x_min or y_max < y_min:
            raise ValueError(f"empty UTM extent: x in [{x_min}, {x_max}], y in [{y_min}, {y_max}]")
        # Snap origin DOWN to a multiple of tile_size_m so adjacent runs over the same
        # area land on the same grid (cross-run reproducibility).
        ox = float(np.floor(x_min / tile_size_m) * tile_size_m)
        oy = float(np.floor(y_min / tile_size_m) * tile_size_m)
        nx = int(np.ceil((x_max - ox) / tile_size_m))
        ny = int(np.ceil((y_max - oy) / tile_size_m))
        return cls(
            origin_x=ox, origin_y=oy,
            nx=max(nx, 1), ny=max(ny, 1),
            tile_size_m=tile_size_m, halo_m=halo_m, resolution_m=resolution_m,
        )

    def tile_size_px(self) -> int:
        """Number of pixels along one edge of a tile's CORE region (excludes halo)."""
        return int(round(self.tile_size_m / self.resolution_m))

    def halo_px(self) -> int:
        """Number of pixels of halo padding on each side of a tile (excludes core)."""
        return int(round(self.halo_m / self.resolution_m))

    def processing_size_px(self) -> int:
        """Number of pixels along one edge of a tile's PROCESSING region (core + 2× halo)."""
        return self.tile_size_px() + 2 * self.halo_px()

    def core_extent(self, tile: TileIndex) -> tuple[float, float, float, float]:
        """Return ``(x_min, y_min, x_max, y_max)`` UTM extent of the tile's core region."""
        x_min = self.origin_x + tile.tile_x * self.tile_size_m
        y_min = self.origin_y + tile.tile_y * self.tile_size_m
        return x_min, y_min, x_min + self.tile_size_m, y_min + self.tile_size_m

    def processing_extent(self, tile: TileIndex) -> tuple[float, float, float, float]:
        """Return ``(x_min, y_min, x_max, y_max)`` UTM extent of the tile's processing
        region (core + halo). This is the bounding box of pixels that get accumulated
        into the tile's raster.
        """
        x_min, y_min, x_max, y_max = self.core_extent(tile)
        return x_min - self.halo_m, y_min - self.halo_m, x_max + self.halo_m, y_max + self.halo_m

    def tiles_touching_extent(
        self, x_min: float, y_min: float, x_max: float, y_max: float,
    ) -> Iterator[TileIndex]:
        """Yield every tile whose **processing** region overlaps the given UTM box.

        Used to figure out which tiles a per-sample BEV footprint contributes to. A
        sample on the edge of a tile may write into both that tile and its neighbour
        via the halo; both must be accumulated into.
        """
        # Convert UTM extent → tile-index range, accounting for halo overlap.
        tx_min = int(np.floor((x_min - self.origin_x - self.halo_m) / self.tile_size_m))
        tx_max = int(np.floor((x_max - self.origin_x + self.halo_m) / self.tile_size_m))
        ty_min = int(np.floor((y_min - self.origin_y - self.halo_m) / self.tile_size_m))
        ty_max = int(np.floor((y_max - self.origin_y + self.halo_m) / self.tile_size_m))
        for tx in range(max(tx_min, 0), min(tx_max + 1, self.nx)):
            for ty in range(max(ty_min, 0), min(ty_max + 1, self.ny)):
                yield TileIndex(tx, ty)

    def utm_to_tile_pixel(
        self, tile: TileIndex, utm_xy: np.ndarray,
    ) -> np.ndarray:
        """Convert ``(N, 2)`` UTM ``(x, y)`` coords to ``(N, 2)`` ``(col, row)`` pixel
        coords inside the tile's processing-region raster. Origin is the tile's
        south-west **processing** corner (``core SW − halo``).
        """
        x_min_proc, y_min_proc, _, _ = self.processing_extent(tile)
        cols = (utm_xy[:, 0] - x_min_proc) / self.resolution_m
        # rows are inverted (south-up vs image-down).
        rows = ((y_min_proc + self.processing_size_px() * self.resolution_m) - utm_xy[:, 1]) / self.resolution_m
        return np.stack([cols, rows], axis=1)

    def tile_pixel_to_utm(
        self, tile: TileIndex, pixel_xy: np.ndarray,
    ) -> np.ndarray:
        """Inverse of :meth:`utm_to_tile_pixel`. ``pixel_xy`` is ``(N, 2)`` ``(col, row)``."""
        x_min_proc, y_min_proc, _, _ = self.processing_extent(tile)
        x_utm = pixel_xy[:, 0] * self.resolution_m + x_min_proc
        y_utm = (y_min_proc + self.processing_size_px() * self.resolution_m) - pixel_xy[:, 1] * self.resolution_m
        return np.stack([x_utm, y_utm], axis=1)

    def all_tiles(self) -> Iterator[TileIndex]:
        """Yield every tile in the grid in raster order (row-major from SW)."""
        for ty in range(self.ny):
            for tx in range(self.nx):
                yield TileIndex(tx, ty)


__all__ = [
    "DEFAULT_HALO_M",
    "DEFAULT_TILE_RESOLUTION_M",
    "DEFAULT_TILE_SIZE_M",
    "TileGrid",
    "TileIndex",
]
