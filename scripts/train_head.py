#!/usr/bin/env python
"""Per-head fine-tune driven by the review-feedback training DB.

Backbone is frozen; only the named head's parameters are updated. Pulls labeled rows from the
training DB matching ``<branch>:<head>``.
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from pathlib import Path

from omegaconf import OmegaConf

import branches  # noqa: F401
from core.registry import registry
from training.head_finetuner import HeadFineTuner
from training.trainer_base import TrainerConfig
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    setup_logging()
    raw = OmegaConf.to_container(OmegaConf.load(args.config), resolve=True)

    BranchCls = registry.get_branch(raw["branch"])
    branch = BranchCls(enabled_heads=[raw["head"]])

    cfg = TrainerConfig(
        epochs=int(raw["trainer"].get("epochs", 3)),
        batch_size=int(raw["trainer"].get("batch_size", 2)),
        num_workers=int(raw["trainer"].get("num_workers", 0)),
        learning_rate=float(raw["trainer"].get("learning_rate", 5e-5)),
        ckpt_dir=Path(raw["trainer"].get("ckpt_dir", "checkpoints")),
        max_iters=raw["trainer"].get("max_iters"),
        dry_run=args.dry_run or bool(raw["trainer"].get("dry_run", False)),
    )

    finetuner = HeadFineTuner(
        branch=branch,
        head_name=raw["head"],
        training_db_path=Path(raw["training_db"]),
        config=cfg,
    )
    finetuner.fit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
