#!/usr/bin/env python
"""Run the pipeline end-to-end and emit HD-map exports + a review queue.

  python scripts/run_inference.py --config configs/pipeline.yaml
  python scripts/run_inference.py --dataset production --data-root /path/to/prod --out outputs/run_002
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from pathlib import Path

from omegaconf import OmegaConf

import branches  # noqa: F401
import data.datasets  # noqa: F401
import export  # noqa: F401
from pipeline.runner import build_runner_from_config
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/pipeline.yaml"))
    parser.add_argument("--dataset", choices=["three_dhd", "production"], help="Override dataset.name in the config")
    parser.add_argument("--data-root", type=Path, help="Override dataset.root in the config")
    parser.add_argument("--split", choices=["train", "val", "test"], help="Override dataset.split (3DHD only)")
    parser.add_argument("--out", type=Path, help="Override out_dir in the config")
    parser.add_argument("--max-samples", type=int, help="Cap the number of samples processed (smoke runs)")
    args = parser.parse_args()

    setup_logging()
    raw = OmegaConf.to_container(OmegaConf.load(args.config), resolve=True)

    if args.dataset:
        raw["dataset"]["name"] = args.dataset
    if args.data_root:
        raw["dataset"]["root"] = str(args.data_root)
    if args.split:
        raw["dataset"]["split"] = args.split
    if args.out:
        raw["out_dir"] = str(args.out)

    runner = build_runner_from_config(raw)
    results = runner.run(max_samples=args.max_samples)
    print(f"Processed {len(results)} samples → {raw['out_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
