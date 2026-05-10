"""``RasterAccumulator`` — splat per-sample dense masks into per-class per-tile rasters.

The accumulator owns one ``(num_classes, processing_size_px, processing_size_px)``
``float32`` tensor per tile, lazy-allocated on first write to keep memory cost
proportional to *covered* tiles rather than the whole grid.

Aggregation is **max** over overlapping samples — any sample that "votes" for a lane
pixel makes that pixel a lane pixel. ``max`` (vs ``mean``) is robust to per-frame
underconfidence (one frame's hesitant 0.4 prediction doesn't drag down a strong 0.9
from another frame); it's also what the SegFormer-style sigmoid output lends itself to.
"""
from __future__ import annotations

from typing import Iterable

import cv2
import numpy as np

from aggregation.tile_grid import TileGrid, TileIndex
from core.vrf import bev_pixel_to_utm
from data.sample import Sample
from loaders.bev_image import BEV_HALF_EXTENT_M, BEV_SIZE_PX


class RasterAccumulator:
    """Per-tile per-class raster accumulator for offline multi-frame fusion.

    Usage:

        grid = TileGrid.from_utm_extent(...)
        acc = RasterAccumulator(grid, classes=["lane", "high_curb", ...])
        for sample, masks_per_class in inference_stream:
            acc.add_sample(sample, masks_per_class)   # masks: dict[class, (H_bev, W_bev) float]
        for tile_idx, mask_per_class in acc.tiles_with_data():
            # extract polylines from mask_per_class[class] for each class
            ...
    """

    def __init__(self, grid: TileGrid, classes: list[str]) -> None:
        self.grid = grid
        self.classes = list(classes)
        self._tiles: dict[TileIndex, np.ndarray] = {}  # tile_index -> (C, P, P) float32 raster

    def add_sample(
        self, sample: Sample, masks_per_class: dict[str, np.ndarray],
    ) -> None:
        """Splat each per-class BEV mask into every tile whose processing region overlaps
        the sample's BEV footprint.

        ``masks_per_class[class]`` must be a ``(BEV_SIZE_PX, BEV_SIZE_PX)`` float array
        in ``[0, 1]`` (sigmoid output), in BEV pixel space (sample-local, ego-centred).
        """
        pose = sample.sample_pose
        # Compute the sample's BEV footprint in UTM (a square of half-extent BEV_HALF_EXTENT_M
        # rotated by pose.yaw_deg). Use the rotated-rectangle's axis-aligned bounding box
        # so we conservatively include every tile the BEV could touch.
        x_min, y_min, x_max, y_max = _sample_utm_aabb(pose)
        for tile_idx in self.grid.tiles_touching_extent(x_min, y_min, x_max, y_max):
            self._splat_into_tile(tile_idx, sample, masks_per_class)

    def _splat_into_tile(
        self,
        tile_idx: TileIndex,
        sample: Sample,
        masks_per_class: dict[str, np.ndarray],
    ) -> None:
        """Project ``masks_per_class`` into ``tile_idx``'s processing raster and merge
        with ``np.maximum``.

        Implementation: per-tile we use ``cv2.warpAffine`` to map the sample's BEV
        ``(BEV_SIZE_PX, BEV_SIZE_PX)`` mask into the tile's processing-pixel space. This
        gives us a single warp per class per tile (cheap; OpenCV is C-optimised).
        """
        P = self.grid.processing_size_px()
        affine = _bev_to_tile_affine(sample, self.grid, tile_idx)
        if affine is None:
            return
        tile = self._tiles.get(tile_idx)
        for cls_idx, cls in enumerate(self.classes):
            mask = masks_per_class.get(cls)
            if mask is None:
                continue
            warped = cv2.warpAffine(
                mask.astype(np.float32),
                affine,
                (P, P),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=0.0,
            )
            if tile is None:
                tile = np.zeros((len(self.classes), P, P), dtype=np.float32)
                self._tiles[tile_idx] = tile
            np.maximum(tile[cls_idx], warped, out=tile[cls_idx])

    def tiles_with_data(self) -> Iterable[tuple[TileIndex, np.ndarray]]:
        """Yield ``(tile_index, (C, P, P) raster)`` for every tile that received any sample.

        Iteration order is insertion order — typically the order in which samples were
        first added to that tile. Downstream extractors don't depend on a specific
        order; they process tiles independently.
        """
        return self._tiles.items()

    def num_tiles_covered(self) -> int:
        """Diagnostic: how many tiles received at least one sample."""
        return len(self._tiles)


def _sample_utm_aabb(pose) -> tuple[float, float, float, float]:
    """Axis-aligned UTM bounding box of a sample's BEV footprint.

    The BEV is a ``(2 * BEV_HALF_EXTENT_M) × (2 * BEV_HALF_EXTENT_M)`` square in VRF,
    centred on ego. Rotated by ``pose.yaw_deg``, its UTM AABB has half-side length
    ``BEV_HALF_EXTENT_M * sqrt(2)`` (worst case, 45° rotation).
    """
    half_diag = BEV_HALF_EXTENT_M * np.sqrt(2.0)
    return pose.x_utm - half_diag, pose.y_utm - half_diag, pose.x_utm + half_diag, pose.y_utm + half_diag


def _bev_to_tile_affine(
    sample: Sample, grid: TileGrid, tile_idx: TileIndex,
) -> np.ndarray | None:
    """Compose the affine that maps BEV pixel coords → tile processing-pixel coords.

    Three transforms chain together:
      1. BEV pixel → VRF metres (use the inverse of `loaders.bev_image.vrf_to_pixel`)
      2. VRF metres → UTM metres (rotate by yaw, translate to pose.x_utm/y_utm)
      3. UTM metres → tile processing-pixel coords (use the tile grid's UTM->pixel map)

    Returns a ``(2, 3)`` affine matrix suitable for ``cv2.warpAffine``, or ``None``
    when the resulting transform has degenerate determinant.
    """
    pose = sample.sample_pose
    # Sample 3 BEV-pixel anchor points; project to UTM via the canonical helper, then
    # to tile-pixel coords; solve for the affine (3 point pairs uniquely determine a 2D
    # affine).
    bev_anchors = np.array([[0, 0], [BEV_SIZE_PX, 0], [0, BEV_SIZE_PX]], dtype=np.float64)
    utm_xyz = bev_pixel_to_utm(bev_anchors, pose)
    tile_xy = grid.utm_to_tile_pixel(tile_idx, utm_xyz[:, :2])
    return cv2.getAffineTransform(bev_anchors.astype(np.float32), tile_xy.astype(np.float32))


__all__ = ["RasterAccumulator"]
