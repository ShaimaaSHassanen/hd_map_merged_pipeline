#!/usr/bin/env python
"""Train the 2.5D ground branch end-to-end.

Phases (THMA-style):
  --phase mae                 self-supervised MAE pre-training on unlabeled BEV crops
  --phase weakly_supervised   weakly-supervised pre-training on noisy single-trajectory labels
  --phase supervised          full supervised fine-tune on multi-pass HD_Map labels (default)
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from pathlib import Path

from omegaconf import OmegaConf

import branches  # noqa: F401  (registry side-effects)
import data.datasets  # noqa: F401
from core.registry import registry
from data.datasets.base import dataset_from_config
from training.trainer_base import TrainerConfig, apply_requires_to_dataset_configs
from training.trainer_ground import GroundTrainer
from utils.logging import setup_logging


def _as_bool(v) -> bool:
    """Coerce a config value to ``bool``.

    Native ``bool`` passes through. Strings (typical from ``${oc.env:...}`` interpolation,
    which always returns strings) are matched case-insensitively against truthy / falsy
    spellings — ``bool("false")`` is ``True`` in Python, which would silently flip the
    intended setting. ``int`` and ``float`` follow Python's standard truthiness rules.
    """
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "1", "yes", "on"):
            return True
        if s in ("false", "0", "no", "off", ""):
            return False
        raise ValueError(f"can't coerce {v!r} to bool")
    return bool(v)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--phase", choices=["mae", "weakly_supervised", "supervised"], default="supervised")
    parser.add_argument("--max-iters", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Build everything but bail before model-forward (smoke)")
    args = parser.parse_args()

    setup_logging()
    raw = OmegaConf.to_container(OmegaConf.load(args.config), resolve=True)

    BranchCls = registry.get_branch(raw["branch"]["name"])
    branch_kwargs = {k: v for k, v in raw["branch"].items() if k != "name"}
    branch = BranchCls(**branch_kwargs)

    apply_requires_to_dataset_configs(raw, branch)

    train_dataset = dataset_from_config(raw["dataset"])
    val_dataset = dataset_from_config(raw["val_dataset"]) if raw.get("val_dataset") else None

    tb_dir = raw["trainer"].get("tensorboard_dir")
    cfg = TrainerConfig(
        epochs=int(raw["trainer"].get("epochs", 10)),
        batch_size=int(raw["trainer"].get("batch_size", 2)),
        num_workers=int(raw["trainer"].get("num_workers", 0)),
        learning_rate=float(raw["trainer"].get("learning_rate", 2e-4)),
        weight_decay=float(raw["trainer"].get("weight_decay", 0.0)),
        grad_clip=raw["trainer"].get("grad_clip"),
        ckpt_dir=Path(raw["trainer"].get("ckpt_dir", "checkpoints")),
        log_every_n_steps=int(raw["trainer"].get("log_every_n_steps", 50)),
        val_every_n_epochs=int(raw["trainer"].get("val_every_n_epochs", 1)),
        val_every_n_steps=(
            int(v) if (v := raw["trainer"].get("val_every_n_steps")) is not None else None
        ),
        max_iters=args.max_iters or raw["trainer"].get("max_iters"),
        dry_run=args.dry_run or bool(raw["trainer"].get("dry_run", False)),
        loss_weights={k: float(v) for k, v in (raw.get("loss_weights") or {}).items()},
        tensorboard_dir=Path(tb_dir) if tb_dir else None,
        device=str(raw["trainer"].get("device", "auto")),
        mixed_precision=_as_bool(raw["trainer"].get("mixed_precision", True)),
    )

    trainer = GroundTrainer(branch=branch, train_dataset=train_dataset, val_dataset=val_dataset, config=cfg)
    trainer.run_phase(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
