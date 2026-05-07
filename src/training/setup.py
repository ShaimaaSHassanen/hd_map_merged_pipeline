"""Shared trainer-construction helper for ``scripts/train.py`` and ``scripts/pretrain_*.py``.

Composes the per-component config tree (`configs/training.yaml` +
`configs/branches/<branch>.yaml` + `configs/datasets/3dhd.yaml` + per-head
`configs/heads/<head>.yaml`) into a fully wired ``BranchTrainer`` subclass instance.

Lives in ``src/training/`` (not ``scripts/``) so it can be imported by every train script
and tested directly. PR-4 split out of `pretrain_ground.py` when the unified `train.py`
landed and made the composition logic shared.
"""
from __future__ import annotations

import inspect
from pathlib import Path
from typing import TYPE_CHECKING

from core.config import load_config
from core.registry import registry
from data.augmentations import build_augmenters_from_config
from data.augmented_dataset import AugmentedDataset
from training.trainer_base import (
    BranchTrainer,
    TrainerConfig,
    build_train_val_datasets,
)

if TYPE_CHECKING:
    from torch import nn


_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_CONFIGS_DIR = _PROJECT_ROOT / "configs"


_BRANCH_TO_TRAINER_CLASS: dict[str, str] = {
    # Branch registry name → ``module:class`` for the trainer subclass that knows how to
    # run that branch's phases. Looked up lazily so importing this module doesn't drag in
    # both ``trainer_ground`` and ``trainer_aerial`` unconditionally.
    "ground_2_5d": "training.trainer_ground:GroundTrainer",
    "aerial_3d": "training.trainer_aerial:AerialTrainer",
}


def _resolve_trainer_class(branch_name: str) -> type[BranchTrainer]:
    spec = _BRANCH_TO_TRAINER_CLASS.get(branch_name)
    if spec is None:
        raise ValueError(
            f"no trainer class registered for branch {branch_name!r}; "
            f"valid: {sorted(_BRANCH_TO_TRAINER_CLASS)}"
        )
    module_path, cls_name = spec.split(":")
    module = __import__(module_path, fromlist=[cls_name])
    return getattr(module, cls_name)


def head_config_path(registry_key: str) -> Path:
    """Map ``head:marking_line:detector`` → ``configs/heads/marking_line_detector.yaml``."""
    if not registry_key.startswith("head:"):
        raise ValueError(f"expected registry key starting with 'head:'; got {registry_key!r}")
    stem = registry_key.removeprefix("head:").replace(":", "_")
    return _CONFIGS_DIR / "heads" / f"{stem}.yaml"


def _instantiate_head(registry_key: str, head_cfg: dict, in_channels: int):
    """Build a head from its registry key + per-head YAML (``loss_weight`` + ``kwargs``)."""
    HeadCls = registry.get_head(registry_key)
    kwargs = dict(head_cfg.get("kwargs", {}))
    sig = inspect.signature(HeadCls.__init__)
    if "in_channels" in sig.parameters and "in_channels" not in kwargs:
        kwargs["in_channels"] = in_channels
    return HeadCls(**kwargs)


def build_trainer(
    branch_cfg_path: Path,
    *,
    max_iters_override: int | None = None,
    dry_run_override: bool = False,
) -> BranchTrainer:
    """Compose configs and construct the right ``BranchTrainer`` subclass for the branch.

    Used by ``scripts/train.py`` (supervised joint training) and the per-branch
    ``scripts/pretrain_<branch>.py`` scripts (branch-specific pre-training phases like MAE,
    KD). Returns a fully wired trainer; the caller picks which phase to run via
    ``trainer.run_phase(<name>)``.

    Composition order (lower in the list overrides earlier):
    1. ``configs/training.yaml`` — shared trainer defaults.
    2. ``configs/branches/<branch>.yaml`` — branch architecture + ``enabled_heads``.
    3. ``configs/datasets/3dhd.yaml`` — dataset properties.
    4. Per-head ``configs/heads/<head>.yaml`` (one per entry in ``enabled_heads``).

    ``max_iters_override`` and ``dry_run_override`` are CLI passthroughs.
    """
    training = load_config(_CONFIGS_DIR / "training.yaml")
    branch_cfg = load_config(branch_cfg_path)
    dataset_cfg = load_config(_CONFIGS_DIR / "datasets" / "3dhd.yaml")["dataset"]

    training_cfg = training["trainer"]
    augmentation_cfg = training.get("augmentation", {})

    # Build the branch (without heads — heads are now top-level).
    branch_kwargs = {k: v for k, v in branch_cfg.items() if k not in ("name", "enabled_heads")}
    BranchCls = registry.get_branch(branch_cfg["name"])
    branch = BranchCls(**branch_kwargs)

    # Build top-level heads from the per-head configs.
    enabled_heads: list[str] = list(branch_cfg.get("enabled_heads") or [])
    head_modules: dict[str, "nn.Module"] = {}
    head_loss_weights: dict[str, float] = {}
    in_channels = getattr(branch, "backbone", None)
    in_channels = in_channels.out_channels if in_channels is not None else 0
    for registry_key in enabled_heads:
        head_cfg = load_config(head_config_path(registry_key))
        head = _instantiate_head(registry_key, head_cfg, in_channels=in_channels)
        head_modules[head.name] = head
        head_loss_weights[head.name] = float(head_cfg.get("loss_weight", 1.0))

    # `build_train_val_datasets` derives the right `enable_*` flags from `branch.requires`
    # (PR-1) and constructs both splits from one dataset config.
    train_dataset, val_dataset = build_train_val_datasets(dataset_cfg, branch)

    # Apply train-time augmentation (val stays raw).
    augmenters = build_augmenters_from_config(augmentation_cfg.get("bev"))
    if augmenters:
        train_dataset = AugmentedDataset(train_dataset, augmenters)

    trainer_cfg = TrainerConfig.from_dict(
        training_cfg,
        max_iters_override=max_iters_override,
        dry_run_override=dry_run_override,
        loss_weights=head_loss_weights,
    )

    TrainerCls = _resolve_trainer_class(branch_cfg["name"])
    return TrainerCls(
        branch=branch,
        train_dataset=train_dataset,
        val_dataset=val_dataset,
        config=trainer_cfg,
        top_level_components={"heads": head_modules},
    )


__all__ = ["build_trainer", "head_config_path"]
