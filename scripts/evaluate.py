#!/usr/bin/env python
"""Evaluate ground-branch predictions against GT (3DHD val/test) — per-class + topology F1.

Loads a trained branch checkpoint, runs inference per sample, and reports the metrics from
:mod:`training.metrics` aggregated across the split. Per-class line / polygon / curb F1 lives
under ``f1/<kind>``; topology-edge F1 lives under ``f1/topology_<relation_type>``.

The script also prints raw GT counts so the dataset's class balance is visible alongside the
metrics — useful when an F1 of 0 turns out to be "no GT in the val split" rather than a bug.
"""
from __future__ import annotations

import _bootstrap  # noqa: F401

import argparse
from collections import Counter
from pathlib import Path

import torch
from omegaconf import OmegaConf

import branches  # noqa: F401  (registry side-effects)
import data.datasets  # noqa: F401
from core.registry import registry
from data.datasets.base import dataset_from_config
from training.metrics import aggregate_metric_dicts, compute_per_sample_metrics
from utils.logging import setup_logging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="Training config (carries dataset + branch sections)")
    parser.add_argument("--split", choices=["val", "test"], default="val")
    parser.add_argument("--phase", default=None, help="Roadmap phase to load checkpoints from (default: HD_MAP_PHASE / 'current').")
    parser.add_argument("--from-run", default=None, help="Specific <run_name> under the phase (default: latest with .pt files).")
    parser.add_argument("--ckpt-dir", type=Path, default=None, help="Direct path to a checkpoint dir; bypasses --phase / --from-run.")
    parser.add_argument("--limit", type=int, default=None, help="Cap the number of samples evaluated")
    args = parser.parse_args()

    setup_logging()
    raw = OmegaConf.to_container(OmegaConf.load(args.config), resolve=True)

    dataset_cfg = raw.get("val_dataset") if args.split == "val" else None
    if dataset_cfg is None:
        dataset_cfg = dict(raw["dataset"])
        dataset_cfg["split"] = args.split
    dataset = dataset_from_config(dataset_cfg)

    BranchCls = registry.get_branch(raw["branch"]["name"])
    branch_kwargs = {k: v for k, v in raw["branch"].items() if k != "name"}
    branch = BranchCls(**branch_kwargs)
    branch.eval()

    # Resolve ckpt dir via the same runs/<phase>/<run>/checkpoints/ layout as run_inference.
    import os
    if args.ckpt_dir is not None:
        ckpt_dir = args.ckpt_dir
    else:
        from training.runs import CHECKPOINTS_SUBDIR, resolve_resume_run
        runs_dir = Path(raw.get("trainer", {}).get("runs_dir", "runs"))
        phase = args.phase or os.environ.get("HD_MAP_PHASE") or raw.get("trainer", {}).get("phase", "current")
        run_dir = resolve_resume_run(runs_dir, phase, args.from_run or "latest")
        if run_dir is None:
            raise SystemExit(
                f"no checkpointed run found under {runs_dir / phase}/. Train first or pass --ckpt-dir."
            )
        ckpt_dir = run_dir / CHECKPOINTS_SUBDIR
    # NOTE: this script's per-component loading + per-sample inference are still on the
    # pre-PR-3c API (`branch.load_weights`, `branch.forward(sample)`). Bringing it onto the
    # current per-head dispatch path (load_component + features-per-branch + heads loop) is
    # tracked separately; until then the loader call below will raise AttributeError.
    branch.load_weights(ckpt_dir)

    n = len(dataset) if args.limit is None else min(args.limit, len(dataset))
    print(f"Evaluating {n} samples from split={args.split} (ckpts: {ckpt_dir})")

    gt_counts: Counter[str] = Counter()
    per_sample_metrics: list[dict[str, float]] = []
    with torch.no_grad():
        for i in range(n):
            sample = dataset[i]
            if not sample.has_gt:
                continue
            for el in sample.gt_elements:
                gt_counts[el.element_type.value] += 1
            preds = branch.forward(sample)
            per_sample_metrics.append(compute_per_sample_metrics(preds, sample.gt_elements))

    print("\nGT element counts:")
    for k, v in sorted(gt_counts.items(), key=lambda kv: -kv[1]):
        print(f"  {k:30s} {v:>6d}")

    metrics = aggregate_metric_dicts(per_sample_metrics)
    print("\nMetrics (mean across samples):")
    if not metrics:
        print("  (no GT samples)")
        return 0
    for k in sorted(metrics):
        print(f"  {k:40s} {metrics[k]:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
