"""Shared trainer-construction helper for ``scripts/train.py`` and ``scripts/pretrain_*.py``.

Composes the per-component config tree (`configs/training.yaml` +
`configs/branches/<branch>.yaml` + `configs/datasets/3dhd.yaml` + per-head
`configs/heads/<head>.yaml` + per-decoder `configs/decoders/<kind>.yaml`) into a fully
wired ``BranchTrainer`` subclass instance.

Lives in ``src/training/`` (not ``scripts/``) so it can be imported by every train script
and tested directly.
"""
from __future__ import annotations

import decoders  # noqa: F401  (registry side-effects)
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
    """Map a head registry key to its per-head YAML.

    ``head:curb`` → ``configs/heads/curb.yaml``
    ``head:marking_line`` → ``configs/heads/marking_line.yaml``
    ``head:road_topology`` → ``configs/heads/road_topology.yaml``
    """
    if not registry_key.startswith("head:"):
        raise ValueError(f"expected registry key starting with 'head:'; got {registry_key!r}")
    stem = registry_key.removeprefix("head:").replace(":", "_")
    return _CONFIGS_DIR / "heads" / f"{stem}.yaml"


def _decoder_short_name(registry_key: str) -> str:
    """Return the bare-name part of a decoder registry key.

    ``decoder:polyline`` → ``polyline``. Used to key the trainer's
    ``top_level_components["decoders"]`` dict and to derive the decoder's checkpoint
    filename (``decoders/<short_name>.pt``).
    """
    if not registry_key.startswith("decoder:"):
        raise ValueError(
            f"expected registry key starting with 'decoder:'; got {registry_key!r}"
        )
    return registry_key.removeprefix("decoder:").replace(":", "_")


def decoder_config_path(registry_key: str) -> Path:
    """Map a decoder registry key to its per-decoder YAML.

    ``decoder:polyline`` → ``configs/decoders/polyline.yaml``
    ``decoder:polygon`` → ``configs/decoders/polygon.yaml``
    """
    return _CONFIGS_DIR / "decoders" / f"{_decoder_short_name(registry_key)}.yaml"


def _instantiate_decoder(registry_key: str, decoder_cfg: dict):
    """Build a decoder from its registry key + per-decoder YAML."""
    DecoderCls = registry.get_decoder(registry_key)
    kwargs = dict(decoder_cfg.get("kwargs", {}))
    return DecoderCls(**kwargs)


def _instantiate_head(
    registry_key: str,
    head_cfg: dict,
    in_channels: int,
    decoder,
):
    """Build a head from its registry key + per-head YAML.

    The decoder is supplied externally (instantiated once per training run, shared across
    heads of the same output shape). The head holds a non-submodule reference to it; it
    isn't included in the head's own state_dict.
    """
    HeadCls = registry.get_head(registry_key)
    kwargs = dict(head_cfg.get("kwargs", {}))
    sig = inspect.signature(HeadCls.__init__)
    if "in_channels" in sig.parameters and "in_channels" not in kwargs:
        kwargs["in_channels"] = in_channels
    # Decoder is None for self-contained heads (e.g. unified-seg owns its own SegFormer
    # encoder + decoder + class head — no shared geometry decoder needed). Pass through
    # only when the head's __init__ actually takes a ``decoder`` kwarg.
    if "decoder" in sig.parameters and decoder is not None:
        kwargs["decoder"] = decoder
    # ``kwargs.dn`` (when present in the head YAML) becomes a DNConfig dataclass — the
    # head's __init__ takes ``dn: DNConfig | None`` not a dict, so we marshal here.
    if "dn" in kwargs and isinstance(kwargs["dn"], dict):
        from training.dn_training import DNConfig
        kwargs["dn"] = DNConfig(**kwargs["dn"])
    return HeadCls(**kwargs)


def _build_decoders_for_heads(head_decoder_keys: dict[str, str]) -> dict[str, "nn.Module"]:
    """Instantiate each unique decoder referenced by any head, keyed by short name.

    ``head_decoder_keys`` maps head registry key → decoder registry key. Returns a dict
    mapping the decoder's short name (``"polyline"``, ``"polygon"``) to the instantiated
    decoder module. Heads share the same decoder instance when their config references
    the same registry key.
    """
    unique_keys = set(head_decoder_keys.values())
    decoders_by_name: dict[str, "nn.Module"] = {}
    for decoder_key in unique_keys:
        decoder_cfg = load_config(decoder_config_path(decoder_key))
        decoder = _instantiate_decoder(decoder_key, decoder_cfg)
        decoders_by_name[_decoder_short_name(decoder_key)] = decoder
    return decoders_by_name


def build_heads_with_shared_decoders(
    enabled_head_keys: list[str],
    *,
    in_channels: int,
) -> tuple[dict[str, "nn.Module"], dict[str, "nn.Module"], dict[str, dict]]:
    """Instantiate every enabled head plus its shared decoder.

    Used by both the trainer (``build_trainer``) and the inference runner
    (``pipeline.runner.build_runner_from_config``) — the head + decoder construction
    sequence is identical across them. Returns:

    - ``heads_by_registry_key``: ``dict[registry_key, head_module]`` keyed by registry key
      (e.g. ``"head:curb"``). Trainer/runner transform to whatever shape they need.
    - ``decoder_modules``: ``dict[short_name, decoder_module]`` keyed by the bare name
      (``"polyline"``, ``"polygon"``). Same instance shared across heads of the same
      output shape.
    - ``head_cfgs``: ``dict[registry_key, raw_yaml_dict]`` so callers can pull
      ``loss_weight`` and other per-head metadata without re-loading the YAML.
    """
    head_cfgs = {key: load_config(head_config_path(key)) for key in enabled_head_keys}
    # Heads with ``decoder: null`` are self-contained (own their own encoder + decoder, e.g.
    # the unified-segmentation head's bundled SegFormer). Skip them when building the
    # shared decoder pool.
    head_decoder_keys = {
        key: cfg["decoder"] for key, cfg in head_cfgs.items() if cfg.get("decoder") is not None
    }
    decoder_modules = _build_decoders_for_heads(head_decoder_keys)

    heads_by_registry_key: dict[str, "nn.Module"] = {}
    for registry_key, head_cfg in head_cfgs.items():
        head_decoder_key = head_cfg.get("decoder")
        decoder_for_head = (
            decoder_modules[_decoder_short_name(head_decoder_key)]
            if head_decoder_key is not None else None
        )
        heads_by_registry_key[registry_key] = _instantiate_head(
            registry_key,
            head_cfg,
            in_channels=in_channels,
            decoder=decoder_for_head,
        )
    return heads_by_registry_key, decoder_modules, head_cfgs


def build_branch_from_config_dict(branch_cfg: dict):
    """Construct a ``Branch`` instance from a parsed ``configs/branches/<branch>.yaml`` dict.

    Single source of truth for branch instantiation. Both ``build_trainer`` (training) and
    ``pipeline.runner.build_runner_from_config`` (inference) call through here so the same
    architecture kwargs (``backbone_variant``, ``bev_crop_size_px``, ``backbone_pretrained``)
    drive both paths — keeping training-vs-inference architectures bit-for-bit identical.
    Drift between them silently breaks checkpoint loading at inference time.

    The ``name`` and ``enabled_heads`` keys are dropped before kwargs are passed; everything
    else is forwarded verbatim to ``BranchCls(**kwargs)``.
    """
    branch_kwargs = {k: v for k, v in branch_cfg.items() if k not in ("name", "enabled_heads")}
    BranchCls = registry.get_branch(branch_cfg["name"])
    return BranchCls(**branch_kwargs)


def resolve_branch_config_path(branch_registry_name: str) -> Path:
    """Find the ``configs/branches/*.yaml`` whose ``name:`` field matches ``branch_registry_name``.

    The yaml filename ("ground.yaml") is the short CLI handle; the inner ``name:`` field
    is the registry key ("ground_2_5d"). Inference paths (``pipeline.yaml``) reference the
    registry key, so the file lookup walks ``configs/branches/`` and matches on ``name:``
    rather than assuming a stem convention. Raises ``ValueError`` if no file matches.
    """
    branches_dir = _CONFIGS_DIR / "branches"
    for yaml_path in sorted(branches_dir.glob("*.yaml")):
        cfg = load_config(yaml_path)
        if cfg.get("name") == branch_registry_name:
            return yaml_path
    raise ValueError(
        f"no configs/branches/*.yaml carries name: {branch_registry_name!r}; "
        f"searched {sorted(p.name for p in branches_dir.glob('*.yaml'))}"
    )


def build_branch_from_name(branch_registry_name: str):
    """Construct a ``Branch`` by registry name (e.g. ``"ground_2_5d"``).

    Resolves the matching ``configs/branches/*.yaml`` via :func:`resolve_branch_config_path`,
    then delegates to :func:`build_branch_from_config_dict`. Convenience entry point for
    callers that have only a registry name (e.g. the inference runner reading
    ``pipeline.yaml``'s ``branches: [- name: ground_2_5d]`` list).
    """
    branch_cfg = load_config(resolve_branch_config_path(branch_registry_name))
    return build_branch_from_config_dict(branch_cfg)


def build_trainer(
    branch_cfg_path: Path,
    *,
    max_iters_override: int | None = None,
    dry_run_override: bool = False,
    phase_override: str | None = None,
    run_name_override: str | None = None,
    resume_from_override: str | None = None,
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

    All ``*_override`` arguments are CLI passthroughs that win over the YAML value.
    """
    training = load_config(_CONFIGS_DIR / "training.yaml")
    branch_cfg = load_config(branch_cfg_path)
    dataset_cfg = load_config(_CONFIGS_DIR / "datasets" / "3dhd.yaml")["dataset"]

    training_cfg = training["trainer"]
    augmentation_cfg = training.get("augmentation", {})

    branch = build_branch_from_config_dict(branch_cfg)

    # Build top-level heads + their shared decoders from configs.
    enabled_heads: list[str] = list(branch_cfg.get("enabled_heads") or [])
    in_channels = getattr(branch, "backbone", None)
    in_channels = in_channels.out_channels if in_channels is not None else 0

    heads_by_registry_key, decoder_modules, head_cfgs = build_heads_with_shared_decoders(
        enabled_heads, in_channels=in_channels
    )
    head_modules = {head.name: head for head in heads_by_registry_key.values()}
    head_loss_weights = {
        heads_by_registry_key[registry_key].name: float(head_cfgs[registry_key].get("loss_weight", 1.0))
        for registry_key in heads_by_registry_key
    }

    # `build_train_val_datasets` derives the right `enable_*` flags from `branch.requires`
    # and constructs both splits from one dataset config.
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
        phase_override=phase_override,
        run_name_override=run_name_override,
        resume_from_override=resume_from_override,
    )

    TrainerCls = _resolve_trainer_class(branch_cfg["name"])
    trainer = TrainerCls(
        branch=branch,
        train_dataset=train_dataset,
        val_dataset=val_dataset,
        config=trainer_cfg,
        top_level_components={"heads": head_modules, "decoders": decoder_modules},
    )

    # Snapshot every parsed config + runtime metadata to <run_dir>/manifest.json so the run
    # is reproducible from the saved file alone (no dependency on the source YAML state at
    # the time of replay). Written once at construction; never updated after.
    from training.runs import write_run_manifest
    write_run_manifest(
        trainer.run_dir,
        configs={
            "trainer": training_cfg,
            "augmentation": augmentation_cfg,
            "branch": branch_cfg,
            "dataset": dataset_cfg,
            "heads": head_cfgs,
        },
        extra={
            "run_dir": str(trainer.run_dir),
            "resume_from_dir": str(trainer.resume_from_dir) if trainer.resume_from_dir else None,
            "branch_cfg_path": str(branch_cfg_path),
        },
    )
    return trainer


__all__ = [
    "build_branch_from_config_dict",
    "build_branch_from_name",
    "build_heads_with_shared_decoders",
    "build_trainer",
    "decoder_config_path",
    "head_config_path",
    "resolve_branch_config_path",
]
