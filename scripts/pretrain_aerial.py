#!/usr/bin/env python
"""Pre-train the 3D aerial branch — branch-specific curricula only.

PR-4 split out the supervised path: that's now `scripts/train.py --branch aerial` (which
runs the `teacher` phase under the hood — the standard supervised loop with focal +
smooth-L1). This script handles aerial-specific specialized training:

  --phase distill   knowledge distillation (THMA Eqs. 2-4) using a previously-trained teacher

KD is technically a supervised method, not pre-training in the SSL sense, but it requires
a previously-trained teacher checkpoint and a separate optimizer schedule — keeping it
out of `train.py` matches the per-branch-curriculum split.
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from pathlib import Path

import branches  # noqa: F401
import data.datasets  # noqa: F401
from training.setup import build_trainer
from utils.logging import setup_logging


_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_BRANCH_CFG = _PROJECT_ROOT / "configs" / "branches" / "aerial.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--branch-config",
        type=Path,
        default=_DEFAULT_BRANCH_CFG,
    )
    parser.add_argument(
        "--phase",
        choices=["distill"],
        required=True,
        help="Which specialized phase to run. For supervised (teacher) training, use scripts/train.py.",
    )
    parser.add_argument("--max-iters", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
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
