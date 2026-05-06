#!/usr/bin/env python
"""Train the 3D aerial branch end-to-end.

Phases:
  --phase teacher    standard supervised loop (focal + smooth-L1)
  --phase distill    knowledge distillation (THMA Eqs. 2-4) using a previously-trained teacher
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from pathlib import Path

from omegaconf import OmegaConf

import branches  # noqa: F401
import data.datasets  # noqa: F401
from core.registry import registry
from data.datasets.base import dataset_from_config
from training.trainer_aerial import AerialTrainer
from training.trainer_base import TrainerConfig, apply_requires_to_dataset_configs
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--phase", choices=["teacher", "distill"], default="teacher")
    parser.add_argument("--max-iters", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    setup_logging()
    raw = OmegaConf.to_container(OmegaConf.load(args.config), resolve=True)

    BranchCls = registry.get_branch(raw["branch"]["name"])
    branch_kwargs = {k: v for k, v in raw["branch"].items() if k != "name"}
    branch = BranchCls(**branch_kwargs)

    apply_requires_to_dataset_configs(raw, branch)

    train_dataset = dataset_from_config(raw["dataset"])
    val_dataset = dataset_from_config(raw["val_dataset"]) if raw.get("val_dataset") else None

    cfg = TrainerConfig(
        epochs=int(raw["trainer"].get("epochs", 10)),
        batch_size=int(raw["trainer"].get("batch_size", 2)),
        num_workers=int(raw["trainer"].get("num_workers", 0)),
        learning_rate=float(raw["trainer"].get("learning_rate", 2e-4)),
        weight_decay=float(raw["trainer"].get("weight_decay", 0.0)),
        grad_clip=raw["trainer"].get("grad_clip"),
        ckpt_dir=Path(raw["trainer"].get("ckpt_dir", "checkpoints")),
        max_iters=args.max_iters or raw["trainer"].get("max_iters"),
        dry_run=args.dry_run or bool(raw["trainer"].get("dry_run", False)),
        loss_weights={k: float(v) for k, v in (raw.get("loss_weights") or {}).items()},
    )

    trainer = AerialTrainer(branch=branch, train_dataset=train_dataset, val_dataset=val_dataset, config=cfg)
    trainer.run_phase(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
