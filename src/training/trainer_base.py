"""Common trainer plumbing — DataLoader / optimizer / loop / categorized checkpointing.

PR-4 added the trainable-component contract: branches own their backbone (via
``Branch.named_components()``); heads / fusion / decoders are top-level and registered
through the trainer's ``top_level_components`` dict. Every component round-trips through
``training.checkpoints.{save_component, load_component, save_best}`` under
``<ckpt_dir>/<category>/<name>.{pt,best.pt,json}``.

PR-4 also added tiered validation (subset-val every N steps, full-val every N epochs) and
iter-based termination (``max_iters`` is the primary stop; ``epochs`` defaults to a high
sentinel so it rarely fires first).

The supervised loss path is feature-centric: ``compute_batch_losses`` runs each branch's
``forward_features_batch`` once, builds a ``features_per_branch: dict[str, Tensor]`` keyed
by branch modality, and dispatches each top-level head's
``compute_loss(features_per_branch, samples)``. With only the ground branch wired today
every head's ``attend_to == ["ground"]``; the dict shape is the multi-modal contract that
the aerial / camera branches plug into without changing the trainer.

Subclasses (``GroundTrainer``, ``AerialTrainer``) override ``run_phase`` hooks. ``--dry-run``
short-circuits before the model forward so the surrounding plumbing (DataLoader, optimizer,
ckpt paths) can be smoke-tested.
"""
from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from typing import Iterator

import torch
from torch import nn, optim
from torch.utils.data import DataLoader, Subset
from tqdm.auto import tqdm

from branches.base import Branch, head_can_run, head_requires_branch_features, modality_key
from core.element import MapElement, stamp_source_branch_if_unset
from core.element_types import ElementType
from data.collate import collate_samples
from data.datasets.base import BaseDataset
from data.sample import Sample
from training.checkpoints import load_component, save_best, save_component
from training.metrics import aggregate_metric_dicts, compute_per_sample_metrics


_REQUIRES_TO_DATASET_FLAGS: dict[str, tuple[str, ...]] = {
    "bev_image": ("enable_bev",),
    "voxel_grid": ("enable_voxelization", "enable_point_cloud"),
    "point_cloud": ("enable_point_cloud",),
}


def dataset_flags_from_requires(requires: list[str]) -> dict[str, bool]:
    """Translate a branch's ``requires`` list into the ``DatasetConfig.enable_*`` flags
    that must be ``True`` for the dataset to actually populate those Sample fields.

    Returns only the flags to set ``True``; everything else stays at the dataset's default.
    """
    flags: dict[str, bool] = {}
    for field_name in requires:
        targets = _REQUIRES_TO_DATASET_FLAGS.get(field_name)
        if targets is None:
            raise ValueError(
                f"unknown Branch.requires field {field_name!r}; "
                f"valid: {sorted(_REQUIRES_TO_DATASET_FLAGS)}"
            )
        for flag in targets:
            flags[flag] = True
    return flags


def apply_requires_to_dataset_configs(raw: dict, branch: Branch) -> None:
    """Mutate the parsed YAML config so each dataset slot's ``enable_*`` flags satisfy
    ``branch.requires``.

    Walks the ``dataset`` and ``val_dataset`` keys; for each slot present, overrides only
    the enable_* flags listed in ``dataset_flags_from_requires(branch.requires)``.
    """
    flags = dataset_flags_from_requires(branch.requires)
    for split_key in ("dataset", "val_dataset"):
        slot = raw.get(split_key)
        if slot is None:
            continue
        for flag_name, flag_value in flags.items():
            slot[flag_name] = flag_value


def _branch_runnable_on(branch: Branch, samples: list[Sample]) -> bool:
    """A branch is runnable on a batch when every sample populates its required fields.

    Underpins the modality-dropout dispatch: branches with unmet ``requires`` are silently
    skipped, their modality is absent from ``features_per_branch``, and downstream heads
    that needed that modality fall back to whichever subset they can attend to (or skip
    too if the intersection is empty).
    """
    if not samples:
        return False
    return all(all(s.has_field(f) for f in branch.requires) for s in samples)


def iter_trainable_components(
    branch: Branch,
    top_level_components: dict[str, dict[str, nn.Module]],
) -> Iterator[tuple[str, str, nn.Module]]:
    """Yield ``(category, name, module)`` for every trainable component a trainer manages.

    Free function so non-trainer callers (PR-5's per-component freeze, ``head_finetuner``,
    eval / export tools) can walk the same set without instantiating a ``BranchTrainer``.

    Branch-owned components come from :meth:`Branch.named_components` (today: backbones);
    top-level components (heads / fusion / decoders) come from ``top_level_components``.

    **Per-class subcomponent layout**: when a top-level head implements
    :meth:`QueryHead.named_subcomponents` and yields one or more ``(sub_name, sub_module)``
    pairs, this iterator yields one component per subcomponent under the slash-pathed name
    ``<head_name>/<sub_name>`` instead of the bundled head module. The per-class classifier
    heads use this so each ``stop_line`` / ``solid`` / ``dashed`` weight set lands in its own
    ``heads/marking_line_classifier/<class>.pt`` file — the active-learning loop (Phase 5,
    on top of Phase 3's per-head fine-tune seam) can ship a single-class delta without
    touching the others.
    """
    yield from branch.named_components()
    for category, modules in top_level_components.items():
        for name, module in modules.items():
            subs = list(getattr(module, "named_subcomponents", lambda: iter(()))())
            if subs:
                for sub_name, sub_module in subs:
                    yield (category, f"{name}/{sub_name}", sub_module)
            else:
                yield (category, name, module)


def build_train_val_datasets(
    dataset_cfg: dict,
    branch: Branch,
) -> tuple[BaseDataset, BaseDataset]:
    """Build train + val datasets from a single per-dataset YAML and a branch.

    The dataset config (e.g. ``configs/datasets/3dhd.yaml``) carries the dataset's intrinsic
    properties; only the ``split`` field varies between train and val. ``Branch.requires``
    drives the ``enable_*`` flags via :func:`apply_requires_to_dataset_configs`.

    Returns ``(train_dataset, val_dataset)``. Used by every train script that consumes the
    PR-4 config layout.
    """
    from data.datasets.base import dataset_from_config

    raw_for_requires = {
        "dataset": {**dataset_cfg, "split": "train"},
        "val_dataset": {**dataset_cfg, "split": "val"},
    }
    apply_requires_to_dataset_configs(raw_for_requires, branch)
    train_dataset = dataset_from_config(raw_for_requires["dataset"])
    val_dataset = dataset_from_config(raw_for_requires["val_dataset"])
    return train_dataset, val_dataset


@dataclass
class TrainerConfig:
    # ─── Termination ─────────────────────────────────────────────────────────
    # ``max_iters`` is the primary stop condition. ``epochs`` defaults to a high sentinel
    # so it rarely fires first; per-run YAMLs typically set ``max_iters: <target>``.
    epochs: int = 10_000
    max_iters: int | None = None

    # ─── Optimizer / batching ────────────────────────────────────────────────
    batch_size: int = 2
    num_workers: int = 0
    learning_rate: float = 1e-4
    weight_decay: float = 0.0
    grad_clip: float | None = 5.0
    # Linear warmup over the first ``lr_warmup_steps`` from ``learning_rate * lr_warmup_start_factor``
    # to ``learning_rate``. After warmup the LR stays at ``learning_rate`` (no decay schedule
    # for now). ``lr_warmup_steps=0`` disables warmup. DETR-family training hits
    # bipartite-matching instability without warmup — early gradients are huge and the
    # optimizer overshoots the basin.
    lr_warmup_steps: int = 1000
    lr_warmup_start_factor: float = 0.01

    # ─── Run organization (TB logs + checkpoints under one folder per run) ───
    # Both TB events and component checkpoints land under
    # ``<runs_dir>/<phase>/<run_name>/{tb, checkpoints}/`` — one self-contained directory
    # per training launch. Auto-resume picks up the latest prior run in the same phase.
    # See :mod:`training.runs` for the path resolver.
    runs_dir: Path = field(default_factory=lambda: Path("runs"))
    phase: str = "current"
    run_name: str | None = None       # None → default_run_name() (UTC timestamp)
    resume_from: str = "latest"       # "latest" | "none" | "<run_name>"
    save_every_n_steps: int | None = None  # periodic latest snapshot; None = end-of-epoch only
    track_best_metric: str = "val_f1/macro"  # which scalar drives ``.best.pt``
    best_metric_mode: str = "max"  # "max" or "min"

    # ─── Validation cadence (tiered) ─────────────────────────────────────────
    # Three cadences, increasing cost. Set whichever match your training duration:
    #   * ``val_every_n_steps_subset``: cheap heartbeat (subset of ``val_subset_size``
    #     samples), tagged ``val_subset/*``, no best-tracking.
    #   * ``val_every_n_steps_full``: canonical full val on a step boundary, tagged
    #     ``val/*``, best-tracking on. Use this when an epoch is too long for end-of-epoch
    #     to be the only canonical-metrics signal (e.g. multi-hour epochs).
    #   * ``val_every_n_epochs``: same canonical full-val path, on epoch boundaries.
    val_every_n_epochs: int = 1
    val_every_n_steps_subset: int | None = None
    val_every_n_steps_full: int | None = None
    val_subset_size: int = 64                 # samples in subset val
    # Number of validation samples per pass to render as BEV+overlay images and write to
    # TensorBoard under ``<prefix>/predictions/<sample_id>``. ``0`` disables the feature
    # (cheap default — image events bloat event files faster than scalars). Bump to ~4-8
    # when you want the IMAGES tab to show what the model is actually predicting on
    # disk, alongside the F1 / loss scalars in the SCALARS tab.
    val_visualize_n_samples: int = 0

    # ─── Logging ─────────────────────────────────────────────────────────────
    log_every_n_steps: int = 50

    # ─── Misc ────────────────────────────────────────────────────────────────
    loss_weights: dict[str, float] = field(default_factory=dict)
    device: str = "auto"  # "cuda", "cuda:N", "cpu", or "auto"
    mixed_precision: bool = True
    dry_run: bool = False

    @classmethod
    def from_dict(
        cls,
        training_cfg: dict,
        *,
        max_iters_override: int | None = None,
        dry_run_override: bool = False,
        loss_weights: dict[str, float] | None = None,
        phase_override: str | None = None,
        run_name_override: str | None = None,
        resume_from_override: str | None = None,
    ) -> "TrainerConfig":
        """Build a ``TrainerConfig`` from the ``training_cfg`` block of a parsed YAML.

        ``max_iters_override`` and ``dry_run_override`` are CLI passthroughs (``--max-iters``,
        ``--dry-run``) that win over the YAML value. ``loss_weights`` comes from the
        per-head config files (caller assembles the dict; trainer doesn't have that
        information itself).
        """
        from core.config import as_bool

        return cls(
            epochs=int(training_cfg.get("epochs", 10_000)),
            max_iters=max_iters_override or training_cfg.get("max_iters"),
            batch_size=int(training_cfg.get("batch_size", 1)),
            num_workers=int(training_cfg.get("num_workers", 0)),
            learning_rate=float(training_cfg.get("learning_rate", 1e-4)),
            weight_decay=float(training_cfg.get("weight_decay", 0.0)),
            grad_clip=training_cfg.get("grad_clip"),
            lr_warmup_steps=int(training_cfg.get("lr_warmup_steps", 1000)),
            lr_warmup_start_factor=float(training_cfg.get("lr_warmup_start_factor", 0.01)),
            runs_dir=Path(training_cfg.get("runs_dir", "runs")),
            phase=str(phase_override or training_cfg.get("phase", "current")),
            run_name=run_name_override or training_cfg.get("run_name"),
            resume_from=str(resume_from_override or training_cfg.get("resume_from", "latest")),
            save_every_n_steps=training_cfg.get("save_every_n_steps"),
            track_best_metric=str(training_cfg.get("track_best_metric", "val_f1/macro")),
            best_metric_mode=str(training_cfg.get("best_metric_mode", "max")),
            log_every_n_steps=int(training_cfg.get("log_every_n_steps", 50)),
            val_every_n_epochs=int(training_cfg.get("val_every_n_epochs", 1)),
            val_every_n_steps_subset=training_cfg.get("val_every_n_steps_subset"),
            val_every_n_steps_full=training_cfg.get("val_every_n_steps_full"),
            val_subset_size=int(training_cfg.get("val_subset_size", 64)),
            val_visualize_n_samples=int(training_cfg.get("val_visualize_n_samples", 0)),
            dry_run=dry_run_override or bool(training_cfg.get("dry_run", False)),
            loss_weights=loss_weights or {},
            device=str(training_cfg.get("device", "auto")),
            mixed_precision=as_bool(training_cfg.get("mixed_precision", False)),
        )


class BranchTrainer:
    """Base trainer. Subclasses (`GroundTrainer`, `AerialTrainer`) override ``run_phase`` hooks.

    PR-4: holds a ``top_level_components: dict[str, dict[str, nn.Module]]`` populated by the
    train script (heads from the YAML's ``enabled_heads`` list, fusion / decoders from
    later PRs). Combined with ``branch.named_components()`` (yields the backbone), the
    trainer iterates the full set on every save / load.
    """

    branch: Branch
    train_dataset: BaseDataset
    val_dataset: BaseDataset | None
    config: TrainerConfig
    top_level_components: dict[str, dict[str, nn.Module]]

    def __init__(
        self,
        branch: Branch,
        train_dataset: BaseDataset,
        val_dataset: BaseDataset | None,
        config: TrainerConfig,
        top_level_components: dict[str, dict[str, nn.Module]] | None = None,
    ) -> None:
        self.branch = branch
        self.train_dataset = train_dataset
        self.val_dataset = val_dataset
        self.config = config
        self.top_level_components = top_level_components or {}
        self.device = self._resolve_device()
        self.branch.to(self.device)
        # Move every top-level component to the same device. Heads / fusion / decoders
        # registered via ``top_level_components`` may be parameter-bearing.
        for cat in self.top_level_components.values():
            for module in cat.values():
                module.to(self.device)
        print(f"[trainer] device={self.device}", flush=True)
        # Resolve the per-run directory layout once at init: <runs_dir>/<phase>/<run_name>/
        # with `tb/` and `checkpoints/` subfolders. Auto-resume looks at the latest prior
        # run in the same phase (excluding this one's freshly-created empty dir).
        from training.runs import (
            CHECKPOINTS_SUBDIR,
            TB_SUBDIR,
            resolve_resume_run,
            resolve_run_dir,
        )
        self.run_dir = resolve_run_dir(
            self.config.runs_dir, self.config.phase, self.config.run_name, create=True,
        )
        self.tb_dir = self.run_dir / TB_SUBDIR
        self.ckpt_dir = self.run_dir / CHECKPOINTS_SUBDIR
        self.resume_from_dir = resolve_resume_run(
            self.config.runs_dir, self.config.phase, self.config.resume_from,
            exclude=self.run_dir,
        )
        print(f"[trainer] run_dir={self.run_dir}", flush=True)
        if self.resume_from_dir is not None:
            print(f"[trainer] resuming from {self.resume_from_dir}", flush=True)
        self.optimizer: optim.Optimizer | None = None
        self.lr_scheduler: optim.lr_scheduler.LRScheduler | None = None
        self._writer = self._build_writer()

    def _resolve_device(self) -> torch.device:
        spec = self.config.device
        if spec == "auto":
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")
        return torch.device(spec)

    def _build_writer(self):
        from torch.utils.tensorboard import SummaryWriter

        print(f"[tensorboard] writing to {self.tb_dir}", flush=True)
        return SummaryWriter(log_dir=str(self.tb_dir))

    def build_loaders(self) -> tuple[DataLoader, DataLoader | None]:
        train_loader = DataLoader(
            self.train_dataset,
            batch_size=self.config.batch_size,
            shuffle=True,
            num_workers=self.config.num_workers,
            collate_fn=collate_samples,
        )
        val_loader = (
            DataLoader(
                self.val_dataset,
                batch_size=self.config.batch_size,
                shuffle=False,
                num_workers=self.config.num_workers,
                collate_fn=collate_samples,
            )
            if self.val_dataset is not None
            else None
        )
        return train_loader, val_loader

    def _iter_unique_parameters(self) -> Iterator[nn.Parameter]:
        """Yield each parameter exactly once across the branch + top-level components.

        ``build_optimizer`` and ``fit()``'s ``grad_clip`` block both want this set; keeping
        the dedup in one place prevents drift if a future PR registers a new top-level
        category (e.g. ``decoders/``).
        """
        seen: set[int] = set()
        for module in (
            self.branch,
            *(m for cat in self.top_level_components.values() for m in cat.values()),
        ):
            for p in module.parameters():
                if id(p) in seen:
                    continue
                seen.add(id(p))
                yield p

    def build_optimizer(self) -> None:
        self.optimizer = optim.Adam(
            list(self._iter_unique_parameters()),
            lr=self.config.learning_rate,
            weight_decay=self.config.weight_decay,
        )
        # Linear warmup over the first ``lr_warmup_steps`` from
        # ``learning_rate * lr_warmup_start_factor`` to ``learning_rate``. After warmup the
        # scheduler keeps the LR at ``learning_rate`` (LinearLR's end_factor=1.0 sticks
        # past total_iters). Stepped once per optimizer.step() in the train loop.
        if self.config.lr_warmup_steps > 0:
            self.lr_scheduler = optim.lr_scheduler.LinearLR(
                self.optimizer,
                start_factor=self.config.lr_warmup_start_factor,
                end_factor=1.0,
                total_iters=self.config.lr_warmup_steps,
            )
            print(
                f"[trainer] lr warmup: {self.config.learning_rate * self.config.lr_warmup_start_factor:.2e} "
                f"→ {self.config.learning_rate:.2e} over {self.config.lr_warmup_steps} steps",
                flush=True,
            )

    def _set_train_mode(self, train: bool) -> None:
        """Toggle ``train()`` / ``eval()`` on the branch and every top-level component.

        Heads / fusion / decoders live outside ``self.branch`` after PR-3c — calling
        ``branch.train()`` alone leaves their dropout / batchnorm in the wrong mode. This
        helper keeps them in sync.
        """
        if train:
            self.branch.train()
        else:
            self.branch.eval()
        for cat in self.top_level_components.values():
            for module in cat.values():
                if train:
                    module.train()
                else:
                    module.eval()

    def _any_enabled_head_requires_branch_features(self) -> bool:
        """True iff at least one enabled head reads from ``features_per_branch``.

        Self-contained heads (``QueryHead.requires_branch_features = False``) own their
        own encoder and ignore the branch features. When *every* enabled head is
        self-contained, the branch backbone forward is wasted compute — skip it.
        """
        heads = self.top_level_components.get("heads", {})
        return any(head_requires_branch_features(h) for h in heads.values())

    def _features_per_branch_batch(self, samples: list) -> dict[str, torch.Tensor]:
        """Run available branches and key the result by modality.

        A branch contributes to the dict only when every sample in the batch has the
        fields the branch declares in ``Branch.requires``. Mixed batches (some samples
        with the modality, some without) skip the branch — caller is responsible for
        sorting samples into homogeneous batches per modality availability.

        Skipped entirely when no enabled head needs branch features (e.g. only the
        unified-seg head is enabled) — eliminates a redundant backbone forward per step.
        """
        out: dict[str, torch.Tensor] = {}
        if not self._any_enabled_head_requires_branch_features():
            return out
        if _branch_runnable_on(self.branch, samples):
            out[modality_key(self.branch)] = self.branch.forward_features_batch(samples)
        return out

    def _predict_one_sample(self, sample: Sample) -> list[MapElement]:
        """Single-sample feature-centric inference for ``validate()``.

        Mirrors the pipeline runner's per-sample path: extract available branch features,
        dispatch to every head whose ``attend_to`` overlaps the available modalities, and
        post-stamp ``SourceInfo.branch`` with the owning branch's name on elements emitted
        with ``branch=""``. Heads with no available modalities are skipped — except heads
        with ``requires_branch_features=False``, which run unconditionally because they
        own their own encoder.
        """
        features_per_branch: dict[str, torch.Tensor] = {}
        if self._any_enabled_head_requires_branch_features() and _branch_runnable_on(self.branch, [sample]):
            features_per_branch[modality_key(self.branch)] = self.branch.forward_features(sample)
        elements: list[MapElement] = []
        for head in self.top_level_components.get("heads", {}).values():
            if not head_can_run(head, features_per_branch):
                continue
            elements.extend(
                stamp_source_branch_if_unset(
                    list(head.forward_inference(features_per_branch, sample)),
                    self.branch.name,
                )
            )
        return elements

    def compute_batch_losses(self, samples: list) -> dict[str, torch.Tensor]:
        """Per-head losses for a batch — feature-centric dispatch with modality dropout.

        One backbone forward per available branch; each head's
        ``compute_loss(features_per_branch, samples)`` consumes the shared feature map and
        returns its scalar loss. Heads with zero overlap between ``attend_to`` and the
        available modalities are silently skipped (no entry in the returned dict). Heads
        not in ``top_level_components["heads"]`` contribute nothing — the dict is keyed by
        ``head.name`` so ``TrainerConfig.loss_weights`` and TensorBoard scalars match
        their YAML entries.
        """
        if not samples:
            return {}
        heads = self.top_level_components.get("heads", {})
        if not heads:
            return {}
        features_per_branch = self._features_per_branch_batch(samples)
        losses: dict[str, torch.Tensor] = {}
        for head_name, head in heads.items():
            if not head_can_run(head, features_per_branch):
                continue
            losses[head_name] = head.compute_loss(features_per_branch, samples)
        return losses

    def weighted_total(self, head_losses: dict[str, torch.Tensor]) -> torch.Tensor:
        """Sum ``head_losses`` weighted by ``config.loss_weights`` (default weight 1.0)."""
        weights = self.config.loss_weights or {}
        terms = []
        for name, value in head_losses.items():
            w = float(weights.get(name, 1.0))
            terms.append(w * value)
        if not terms:
            return torch.zeros((), requires_grad=True)
        return torch.stack(terms).sum()

    def _validate_sample_against_requires(self) -> None:
        if not self.branch.requires:
            return
        sample = self.train_dataset[0]
        missing = [f for f in self.branch.requires if not sample.has_field(f)]
        if missing:
            raise ValueError(
                f"branch '{self.branch.name}' requires {missing} but DatasetConfig has "
                f"the matching enable_* flag disabled (or the source data is empty). "
                f"Either flip the flag in the dataset config or drop the field from "
                f"Branch.requires."
            )

    def _iter_components(self) -> Iterator[tuple[str, str, nn.Module]]:
        """Thin wrapper for :func:`iter_trainable_components` against this trainer's state."""
        return iter_trainable_components(self.branch, self.top_level_components)

    def _load_all_components(self) -> None:
        """Cold-start fallback per category: missing ``.pt`` is fine, just log it.

        Loads from ``self.resume_from_dir / "checkpoints"`` when auto-resume found a prior
        run in the same phase; otherwise cold-starts (every module relies on its
        ``__init__``-time default). ``load_component`` returns ``False`` when the file is
        missing — that's the cold-start signal.
        """
        if self.resume_from_dir is None:
            print("[trainer] no prior run to resume from — cold-starting all components", flush=True)
            return
        from training.runs import CHECKPOINTS_SUBDIR
        load_root = self.resume_from_dir / CHECKPOINTS_SUBDIR
        for category, name, module in self._iter_components():
            loaded = load_component(module, load_root, category=category, name=name)
            if loaded:
                print(f"[trainer] loaded {category}/{name}.pt", flush=True)
            else:
                print(
                    f"[trainer] {category}/{name}.pt missing in resume run — cold-starting",
                    flush=True,
                )

    def _save_all_components(self, *, epoch: int, step: int) -> None:
        """Periodic / end-of-epoch save: every component's latest ``.pt`` snapshot."""
        for category, name, module in self._iter_components():
            save_component(
                module,
                self.ckpt_dir,
                category=category,
                name=name,
                metadata={"epoch": epoch, "step": step},
            )

    def _save_best_components(self, *, metric_value: float, epoch: int, step: int) -> None:
        """Tracked-metric improved → write ``.best.pt`` for every component."""
        for category, name, module in self._iter_components():
            save_best(
                module,
                self.ckpt_dir,
                category=category,
                name=name,
                metric_value=metric_value,
                metric_name=self.config.track_best_metric,
                mode=self.config.best_metric_mode,
                metadata={"epoch": epoch, "step": step},
            )

    def _run_full_val_and_track_best(
        self, val_loader: DataLoader, epoch: int, step: int
    ) -> dict[str, float]:
        """Run the canonical full-val pass and update ``.best.pt`` if the tracked metric improved.

        Single source of truth for the "full val + best-tracking" recipe — called from both
        the step-based (``val_every_n_steps_full``) and epoch-end (``val_every_n_epochs``)
        validation triggers. Callers handle their own ``_set_train_mode(True)`` reset
        afterward (the epoch path doesn't need it; the step path does).
        """
        metrics = self._run_validation(
            val_loader, epoch, step, subset_size=None, scalar_prefix="val"
        )
        tracked = metrics.get(self.config.track_best_metric)
        if tracked is not None:
            self._save_best_components(metric_value=float(tracked), epoch=epoch, step=step)
        return metrics

    def fit(self) -> None:
        self._validate_sample_against_requires()
        train_loader, val_loader = self.build_loaders()
        if self.optimizer is None:
            self.build_optimizer()
        self._load_all_components()

        amp_enabled = self.config.mixed_precision and self.device.type == "cuda"
        scaler = torch.amp.GradScaler("cuda", enabled=amp_enabled)
        if amp_enabled:
            print("[trainer] mixed_precision=fp16 (autocast on)", flush=True)

        global_step = 0
        try:
            for epoch in range(self.config.epochs):
                self._set_train_mode(True)
                progress = tqdm(
                    train_loader,
                    desc=f"epoch {epoch}",
                    unit="step",
                    dynamic_ncols=True,
                    leave=True,
                )
                for batch in progress:
                    if self.config.dry_run:
                        return
                    samples = batch["samples"]
                    with torch.amp.autocast("cuda", dtype=torch.float16, enabled=amp_enabled):
                        head_losses = self.compute_batch_losses(samples)
                        loss = self.weighted_total(head_losses)

                    self.optimizer.zero_grad()
                    scaler.scale(loss).backward()
                    if self.config.grad_clip is not None:
                        scaler.unscale_(self.optimizer)
                        # Clip across every trainable component — branch + top-level heads /
                        # fusion / decoders. Pre-PR-5 this clipped only branch params, which
                        # was correct when heads lived under ``branch.heads`` but missed all
                        # top-level params after PR-3c.
                        torch.nn.utils.clip_grad_norm_(
                            list(self._iter_unique_parameters()), self.config.grad_clip
                        )
                    scaler.step(self.optimizer)
                    scaler.update()
                    if self.lr_scheduler is not None:
                        self.lr_scheduler.step()

                    global_step += 1
                    progress.set_postfix(loss=f"{loss.item():.4f}", step=global_step)
                    self._log_train_step(global_step, epoch, loss, head_losses)

                    full_val_due = (
                        self.config.val_every_n_steps_full is not None
                        and val_loader is not None
                        and global_step % self.config.val_every_n_steps_full == 0
                    )
                    subset_val_due = (
                        self.config.val_every_n_steps_subset is not None
                        and val_loader is not None
                        and global_step % self.config.val_every_n_steps_subset == 0
                    )

                    # Skip the cheap subset run when the full-val is about to do the same
                    # work this step — the full pass is a strict superset of the subset.
                    if subset_val_due and not full_val_due:
                        self._run_validation(
                            val_loader,
                            epoch,
                            global_step,
                            subset_size=self.config.val_subset_size,
                            scalar_prefix="val_subset",
                        )
                        self._set_train_mode(True)

                    # Step-based full validation — same path as the epoch-end pass, with
                    # canonical ``val/*`` scalars and best-tracking. Use this when an epoch
                    # is too long for end-of-epoch to be the only canonical signal.
                    if full_val_due:
                        self._run_full_val_and_track_best(val_loader, epoch, global_step)
                        self._set_train_mode(True)

                    # Periodic latest-snapshot save (no .best update, no val cost).
                    if (
                        self.config.save_every_n_steps is not None
                        and global_step % self.config.save_every_n_steps == 0
                    ):
                        self._save_all_components(epoch=epoch, step=global_step)

                    # Iter-based termination — primary stop.
                    if self.config.max_iters is not None and global_step >= self.config.max_iters:
                        progress.close()
                        self._save_all_components(epoch=epoch, step=global_step)
                        return

                progress.close()

                # End-of-epoch full validation + best-tracking.
                if val_loader is not None and (epoch + 1) % self.config.val_every_n_epochs == 0:
                    self._run_full_val_and_track_best(val_loader, epoch, global_step)
                self._save_all_components(epoch=epoch, step=global_step)
        finally:
            if self._writer is not None:
                self._writer.flush()
                self._writer.close()

    def _run_validation(
        self,
        val_loader: DataLoader,
        epoch: int,
        global_step: int,
        *,
        subset_size: int | None = None,
        scalar_prefix: str = "val",
    ) -> dict[str, float]:
        """Run ``validate()`` and emit its metrics under ``<scalar_prefix>/...`` to TensorBoard.

        ``subset_size=None`` runs the full val pass (canonical metrics for the baseline
        doc); a non-None value runs the cheap tiered-validation subset and tags scalars
        under ``val_subset/*`` so they don't poison the canonical ``val/*`` series.
        """
        metrics = self.validate(
            val_loader,
            subset_size=subset_size,
            image_prefix=scalar_prefix,
            global_step=global_step,
        )
        if not metrics:
            return {}
        # ``validate()`` returns flat keys like ``"val_loss/curbs"`` and ``"val_f1/macro"``
        # — the ``val_<family>`` token is one piece. Replace just the leading ``val_`` with
        # ``<scalar_prefix>/`` so the family token (``loss``/``pr``/``re``/``f1``/``gt_count``)
        # survives in the TensorBoard scalar name. Splitting on ``/`` here would drop the
        # family token entirely and collide every metric for the same kind into one scalar.
        retagged = {
            (scalar_prefix + "/" + k[len("val_"):] if k.startswith("val_") else k): v
            for k, v in metrics.items()
        }
        if self._writer is not None:
            for k, v in retagged.items():
                self._writer.add_scalar(k, v, global_step)
            self._writer.flush()
        loss_keys = [k for k in retagged if "/loss/" in k.replace("val_subset", "val")]
        loss_mean = (sum(retagged[k] for k in loss_keys) / len(loss_keys)) if loss_keys else 0.0
        f1_macro = retagged.get(f"{scalar_prefix}/f1/macro", 0.0)
        topo_f1 = retagged.get(f"{scalar_prefix}/f1/topology_macro", 0.0)
        kind = "val" if subset_size is None else f"val/subset[{subset_size}]"
        tqdm.write(
            f"  [{kind}] step={global_step} epoch={epoch} "
            f"loss={loss_mean:.4f} f1_macro={f1_macro:.4f} f1_topology_macro={topo_f1:.4f}",
            file=sys.stderr,
        )
        # Return the canonically-keyed (val_*) metrics so callers like the best-tracker can
        # look up ``val_f1/macro`` without caring whether it came from a full or subset run.
        return metrics

    def _log_train_step(
        self,
        global_step: int,
        epoch: int,
        total_loss: torch.Tensor,
        head_losses: dict[str, torch.Tensor],
    ) -> None:
        if self._writer is not None:
            self._writer.add_scalar("train/loss/total", float(total_loss.item()), global_step)
            for name, value in head_losses.items():
                self._writer.add_scalar(f"train/loss/{name}", float(value.item()), global_step)
            if self.optimizer is not None:
                lr = self.optimizer.param_groups[0].get("lr", 0.0)
                self._writer.add_scalar("train/lr", float(lr), global_step)
        if global_step % self.config.log_every_n_steps == 0:
            tqdm.write(
                f"  [train] step={global_step} epoch={epoch} loss={total_loss.item():.4f}",
                file=sys.stderr,
            )

    def _write_prediction_image(
        self,
        sample: Sample,
        predictions: list[MapElement],
        *,
        prefix: str,
        global_step: int,
    ) -> None:
        """Render one BEV+overlay image and emit it under ``<prefix>/predictions/<sample_id>``.

        Late-imported so the trainer doesn't pull cv2 / numpy-array shaping into the hot
        scalar path on runs that leave ``val_visualize_n_samples=0`` (the default).
        """
        if self._writer is None:
            return
        from training.tb_visualizations import render_sample_predictions

        try:
            img_chw = render_sample_predictions(
                sample, predictions, gt_elements=sample.gt_elements,
            )
        except Exception:  # noqa: BLE001  visualisation must never break training
            return
        sample_tag = sample.key.replace("/", "_")
        self._writer.add_image(f"{prefix}/predictions/{sample_tag}", img_chw, global_step)

    def validate(
        self,
        val_loader: DataLoader,
        *,
        subset_size: int | None = None,
        image_prefix: str | None = None,
        global_step: int = 0,
    ) -> dict[str, float]:
        """Per-head val loss + per-``kind`` precision / recall / F1.

        ``subset_size=None`` (default) iterates the full ``val_loader``. A non-``None``
        value caps batches at ``ceil(subset_size / batch_size)`` for the cheap tiered run.

        Returned keys (prefix is always ``val_*`` regardless of subset/full — the caller
        re-tags them for TensorBoard):
        - ``val_loss/<head>`` — mean per-head loss
        - ``val_pr/<kind>`` / ``val_re/<kind>`` / ``val_f1/<kind>`` — per-class metric
        - ``val_pr/topology_<relation_type>`` etc. — per-edge metric
        - ``val_f1/macro`` and ``val_f1/topology_macro`` — summary scalars
        """
        self._set_train_mode(False)
        loss_sums: dict[str, float] = {}
        n_loss_batches = 0
        per_sample_metrics: list[dict[str, float]] = []
        gt_kind_counts: Counter[str] = Counter()
        seen_samples = 0
        viz_budget = (
            self.config.val_visualize_n_samples
            if image_prefix is not None and self._writer is not None
            else 0
        )

        with torch.no_grad():
            for batch in val_loader:
                if subset_size is not None and seen_samples >= subset_size:
                    break
                if not batch["has_gt"]:
                    continue
                samples = batch["samples"]
                if subset_size is not None:
                    samples = samples[: subset_size - seen_samples]
                head_losses = self.compute_batch_losses(samples)
                for k, v in head_losses.items():
                    loss_sums[k] = loss_sums.get(k, 0.0) + float(v.item())
                n_loss_batches += 1
                for sample in samples:
                    preds = self._predict_one_sample(sample)
                    per_sample_metrics.append(
                        compute_per_sample_metrics(preds, sample.gt_elements or [])
                    )
                    if viz_budget > 0:
                        self._write_prediction_image(
                            sample, preds, prefix=image_prefix, global_step=global_step,
                        )
                        viz_budget -= 1
                    for el in sample.gt_elements or []:
                        if el.element_type in (
                            ElementType.MARKING_LINE,
                            ElementType.MARKING_POLYGON,
                            ElementType.CURB,
                        ):
                            gt_kind_counts[el.kind or el.element_type.value] += 1
                        elif el.element_type is ElementType.RELATION:
                            rel_type = (el.attributes or {}).get("relation_type")
                            if rel_type is not None:
                                gt_kind_counts[f"topology_{rel_type}"] += 1
                seen_samples += len(samples)

        out: dict[str, float] = {}
        if n_loss_batches > 0:
            for k, v in loss_sums.items():
                out[f"val_loss/{k}"] = v / n_loss_batches
        for k, v in aggregate_metric_dicts(per_sample_metrics).items():
            out[f"val_{k}"] = v
        for kind, count in gt_kind_counts.items():
            out[f"val_gt_count/{kind}"] = float(count)
        for prefix in ("val_pr", "val_re", "val_f1"):
            kind_keys = [
                k for k in out if k.startswith(f"{prefix}/") and not k.startswith(f"{prefix}/topology_")
            ]
            if kind_keys:
                out[f"{prefix}/macro"] = sum(out[k] for k in kind_keys) / len(kind_keys)
            topo_keys = [
                k
                for k in out
                if k.startswith(f"{prefix}/topology_") and k != f"{prefix}/topology_macro"
            ]
            if topo_keys:
                out[f"{prefix}/topology_macro"] = sum(out[k] for k in topo_keys) / len(topo_keys)
        return out


__all__ = [
    "BranchTrainer",
    "TrainerConfig",
    "apply_requires_to_dataset_configs",
    "build_train_val_datasets",
    "dataset_flags_from_requires",
    "iter_trainable_components",
]
