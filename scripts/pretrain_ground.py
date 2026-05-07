#!/usr/bin/env python
"""Pre-train the 2.5D ground branch — branch-specific curricula only.

PR-4 split out the supervised path: that's now `scripts/train.py --branch ground`. This
script handles the branch-specific pre-training phases (MAE on unlabeled BEV crops,
weakly-supervised on noisy single-trajectory labels) — curricula that don't generalize to
the aerial branch and don't fit the unified supervised script.

Phases:
  --phase mae                 self-supervised MAE on unlabeled BEV crops
  --phase weakly_supervised   weakly-supervised pre-training on noisy single-trajectory labels
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from pathlib import Path

import branches  # noqa: F401  (registry side-effects)
import data.datasets  # noqa: F401
from training.setup import build_trainer
from utils.logging import setup_logging


_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_BRANCH_CFG = _PROJECT_ROOT / "configs" / "branches" / "ground.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--branch-config",
        type=Path,
        default=_DEFAULT_BRANCH_CFG,
        help="Path to the branch architecture YAML (default: configs/branches/ground.yaml)",
    )
    parser.add_argument(
        "--phase",
        choices=["mae", "weakly_supervised"],
        required=True,
        help="Which pre-training phase to run. For supervised training, use scripts/train.py.",
    )
    parser.add_argument("--max-iters", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Build everything but bail before model-forward (smoke)")
    args = parser.parse_args()

    setup_logging()
    trainer = build_trainer(
        args.branch_config,
        max_iters_override=args.max_iters,
        dry_run_override=args.dry_run,
    )
    trainer.run_phase(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
