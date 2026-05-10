"""BEV image loader — handles both pre-rendered PNGs and on-the-fly generation.

The 2.5D BEV branch consumes a 3-channel `(intensity, max-z, min-z)` image at 1024×1024 with 0.05
m/px resolution, ego-rotated (forward = up), per the THMA spec. Many 3DHD samples have a
pre-rendered PNG at ``HD_BEV/<run>/<ID:06d>.png``; the rest must be projected on the fly.

This module owns the loader contract; the actual on-the-fly projection lives in
``data.transforms.bev_project`` so it can be reused (and unit-tested) without IO concerns.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image

if TYPE_CHECKING:
    from data.point_cloud import PointCloud
    from loaders.split_index import SamplePose

BEV_SIZE_PX = 1024
BEV_RESOLUTION_M = 0.05
BEV_HALF_EXTENT_M = BEV_SIZE_PX * BEV_RESOLUTION_M / 2.0  # 25.6 m


def vrf_to_pixel(vrf_xy: np.ndarray) -> np.ndarray:
    """Project ``(N, 2)`` vehicle-frame xy in metres to ``(N, 2)`` BEV pixel ``(col, row)``.

    Convention: BEV is ``BEV_SIZE_PX``² with ego at the centre; vehicle heading points up
    in the image. VRF +x (forward) → decreasing row; VRF +y (left) → decreasing col.
    Mirror of :mod:`data.transforms.bev_project`'s point-cloud rasterization — keep the
    two in sync if either changes.

    Used by the visualizer (`scripts/visualize_inference.py`) and by the segmentation-head
    GT rasterization path (`heads/unified_seg.py`'s `_rasterize_multiclass_gt`).
    """
    centre = BEV_SIZE_PX / 2.0
    cols = centre - vrf_xy[:, 1] / BEV_RESOLUTION_M
    rows = centre - vrf_xy[:, 0] / BEV_RESOLUTION_M
    return np.stack([cols, rows], axis=1)


def load(
    sample_pose: "SamplePose",
    dataset_root: Path | str,
    point_cloud: "PointCloud | None" = None,
) -> np.ndarray:
    """Load BEV for a sample. Tries pre-rendered PNG first, falls back to on-the-fly projection.

    Returns ``np.ndarray`` of shape ``(H, W, 3)`` ``uint8`` — H = W = ``BEV_SIZE_PX``.
    """
    dataset_root = Path(dataset_root)
    if sample_pose.bev_path:
        png_path = dataset_root / sample_pose.bev_path
        if png_path.exists():
            return _load_png(png_path)

    if point_cloud is None:
        raise FileNotFoundError(
            f"BEV not pre-rendered for {sample_pose.key} and no point cloud supplied for fallback."
        )

    from data.transforms.bev_project import project_to_bev

    return project_to_bev(point_cloud)


def _load_png(path: Path) -> np.ndarray:
    img = np.asarray(Image.open(path).convert("RGB"))
    if img.shape != (BEV_SIZE_PX, BEV_SIZE_PX, 3):
        raise ValueError(f"Expected BEV PNG of shape ({BEV_SIZE_PX}, {BEV_SIZE_PX}, 3); got {img.shape} at {path}")
    return img.astype(np.uint8)


def precompute_missing(
    sample_poses: list["SamplePose"],
    dataset_root: Path | str,
    point_cloud_loader,
    out_dir: Path | str | None = None,
) -> int:
    """Render and cache BEV PNGs for any sample lacking a ``bev_path``.

    ``point_cloud_loader(sample_pose) -> PointCloud`` is the caller-supplied callback that builds
    the cropped, normalized PC for a sample. ``out_dir`` defaults to ``<dataset_root>/HD_BEV``.

    Returns the number of PNGs written.
    """
    dataset_root = Path(dataset_root)
    out_dir = Path(out_dir) if out_dir is not None else dataset_root / "HD_BEV"

    written = 0
    for pose in sample_poses:
        target = out_dir / pose.run_name / f"{pose.sample_id:06d}.png"
        if pose.bev_path and (dataset_root / pose.bev_path).exists():
            continue
        if target.exists():
            continue

        pc = point_cloud_loader(pose)
        if pc is None:
            continue

        from data.transforms.bev_project import project_to_bev

        img = project_to_bev(pc)
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img).save(target)
        written += 1
    return written


__all__ = [
    "BEV_HALF_EXTENT_M", "BEV_RESOLUTION_M", "BEV_SIZE_PX",
    "load", "precompute_missing", "vrf_to_pixel",
]
