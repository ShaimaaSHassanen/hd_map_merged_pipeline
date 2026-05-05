#!/usr/bin/env python
"""Sanity-check the dataset by loading a few samples and reporting their shapes.

Useful as a smoke test for the IO + transforms layer before kicking off training. Optionally
pre-renders BEV PNGs for samples that don't have one.
"""
from __future__ import annotations

import _bootstrap  # noqa: F401  (path setup must run first)

import argparse
from pathlib import Path

from omegaconf import OmegaConf

# Force registry side-effects so dataset names resolve.
import data.datasets  # noqa: F401
from core.registry import registry
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="Path to a configs/dataset/*.yaml")
    parser.add_argument("--limit", type=int, default=5, help="Max samples to load")
    parser.add_argument("--precompute-bev", action="store_true", help="Render and cache missing BEV PNGs")
    args = parser.parse_args()

    setup_logging()
    cfg = OmegaConf.load(args.config)
    cfg = OmegaConf.to_container(cfg, resolve=True)

    DatasetCls = registry.get_dataset(cfg["name"])
    config_param = DatasetCls.__init__.__annotations__["config"]
    fields = {k: v for k, v in cfg.items() if k != "name"}
    fields["root"] = Path(fields["root"])

    # Map ``crop`` dict → CropExtent3D
    if "crop" in fields and isinstance(fields["crop"], dict):
        from core.geometry import CropExtent3D

        fields["crop"] = CropExtent3D(**fields["crop"])

    dataset = DatasetCls(config_param(**fields))
    print(f"Dataset: {cfg['name']}, total samples: {len(dataset)}")

    for i in range(min(args.limit, len(dataset))):
        sample = dataset[i]
        n_pts = len(sample.point_cloud)
        bev_shape = sample.bev_image.shape
        n_voxels = len(sample.voxel_grid) if sample.voxel_grid else 0
        n_gt = len(sample.gt_elements) if sample.has_gt else 0
        print(
            f"[{i}] key={sample.key:30s} pts={n_pts:>8d} bev={bev_shape} "
            f"voxels={n_voxels:>6d} gt_elements={n_gt:>4d}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
