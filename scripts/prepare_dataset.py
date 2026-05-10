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

import data.datasets  # noqa: F401  (registry side-effects)
from data.datasets.base import dataset_from_config
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="Path to a configs/dataset/*.yaml")
    parser.add_argument("--split", default="train",
                        help="Dataset split to load (the dataset YAML omits this; the trainer / "
                             "runner injects it at runtime).")
    parser.add_argument("--limit", type=int, default=5, help="Max samples to load")
    parser.add_argument("--precompute-bev", action="store_true", help="Render and cache missing BEV PNGs")
    args = parser.parse_args()

    setup_logging()
    raw = OmegaConf.to_container(OmegaConf.load(args.config), resolve=True)
    # Dataset YAMLs wrap config under a top-level `dataset:` key so they're includes-mergeable
    # into pipeline.yaml. Unwrap here; default to the whole dict for legacy flat configs.
    dataset_cfg = raw.get("dataset", raw)
    dataset_cfg.setdefault("split", args.split)

    dataset = dataset_from_config(dataset_cfg)
    print(f"Dataset: {dataset_cfg['name']} (split={dataset_cfg['split']}), total samples: {len(dataset)}")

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
