#!/usr/bin/env python
"""Unified supervised training — picks the branch via ``--branch`` and runs its supervised phase.

PR-4 introduced this script. Before, ``train_ground.py`` and ``train_aerial.py`` were 90%
identical because branches no longer own heads (PR-3c) — the only meaningful difference was
which trainer subclass / branch class got instantiated. This script collapses them into one,
delegating per-branch construction to ``training.setup.build_trainer`` (which composes the
config tree the same way for every branch).

Branch-specific *pre-training* phases (MAE on unlabeled BEV crops for ground; KD distillation
for aerial) live in ``scripts/pretrain_<branch>.py`` because their curricula are
fundamentally per-branch and don't fit the unified shape.

Mapping ``--branch <name>`` → trainer phase:
  ground  → ``run_phase("supervised")``
  aerial  → ``run_phase("teacher")``     # the aerial trainer's supervised path

Phase 4 will extend this to multi-branch training (single optimizer over multiple branches'
parameters + cross-modal heads). For now, ``--branch`` takes a single name.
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
_CONFIGS_DIR = _PROJECT_ROOT / "configs"


# Per-branch supervised-phase identifier. Different trainer subclasses spell their
# "standard supervised loop" differently; this map collapses that surface.
_BRANCH_TO_SUPERVISED_PHASE: dict[str, str] = {
    "ground": "supervised",
    "aerial": "teacher",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--branch",
        choices=sorted(_BRANCH_TO_SUPERVISED_PHASE),
        required=True,
        help="Which branch to train. Default branch-config is configs/branches/<branch>.yaml.",
    )
    parser.add_argument(
        "--branch-config",
        type=Path,
        default=None,
        help="Override the default branch architecture YAML (configs/branches/<branch>.yaml).",
    )
    parser.add_argument("--max-iters", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Build everything but bail before model-forward (smoke)")
    args = parser.parse_args()

    setup_logging()
    branch_cfg_path = args.branch_config or (_CONFIGS_DIR / "branches" / f"{args.branch}.yaml")
    trainer = build_trainer(
        branch_cfg_path,
        max_iters_override=args.max_iters,
        dry_run_override=args.dry_run,
    )
    trainer.run_phase(_BRANCH_TO_SUPERVISED_PHASE[args.branch])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
