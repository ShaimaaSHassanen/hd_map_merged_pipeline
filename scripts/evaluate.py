#!/usr/bin/env python
"""Evaluate branch predictions against GT (3DHD val/test only) — RE / PR / F1 per element type.

Skeleton — depends on branch.forward being implemented. Today reports the dataset stats so the
plumbing is exercised end-to-end.
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from collections import Counter
from pathlib import Path

from omegaconf import OmegaConf

import branches  # noqa: F401
import data.datasets  # noqa: F401
from core.registry import registry
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/dataset/3dhd_cityscenes.yaml"))
    parser.add_argument("--split", choices=["val", "test"], default="val")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    setup_logging()
    raw = OmegaConf.to_container(OmegaConf.load(args.config), resolve=True)
    raw["split"] = args.split

    DatasetCls = registry.get_dataset(raw["name"])
    fields = {k: v for k, v in raw.items() if k != "name"}
    fields["root"] = Path(fields["root"])
    if "crop" in fields and isinstance(fields["crop"], dict):
        from core.geometry import CropExtent3D
        fields["crop"] = CropExtent3D(**fields["crop"])
    dataset = DatasetCls(DatasetCls.__init__.__annotations__["config"](**fields))

    counts: Counter[str] = Counter()
    for i in range(min(args.limit, len(dataset))):
        sample = dataset[i]
        if not sample.has_gt:
            continue
        for el in sample.gt_elements:
            counts[el.element_type.value] += 1

    print("GT element counts (from first", args.limit, "samples):")
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {k:30s} {v:>6d}")
    # TODO: once branch.forward is implemented, run inference per sample and compute RE/PR/F1
    # using core.geometry distances + per-type IoU criteria (3DHDNet §V-A).
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
