"""Common trainer plumbing — DataLoader / optimizer / loop / checkpointing.

Subclasses add branch-specific phases (MAE pre-train, weakly-supervised stage, knowledge
distillation). The supervised path uses ``branch.compute_loss_batch(samples)`` when the branch
exposes it (true-batched forward — one backbone pass per batch); otherwise falls back to a
per-sample loop. ``--dry-run`` short-circuits before the model forward so the surrounding
plumbing (DataLoader, optimizer, ckpt paths) can be smoke-tested.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import torch
from torch import optim
from torch.utils.data import DataLoader
from tqdm.auto import tqdm

from branches.base import Branch
from data.collate import collate_samples
from data.datasets.base import BaseDataset
from training.checkpoints import save_checkpoint
from collections import Counter

from core.element_types import ElementType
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
    Train scripts call this and merge the result into the YAML-parsed dataset dict so a
    branch with ``requires=["bev_image"]`` automatically forces ``enable_bev=True`` even if
    the YAML left it unset (or set it ``False`` by mistake).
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

    Walks the ``dataset`` and ``val_dataset`` keys; for each slot present, overrides
    only the enable_* flags listed in ``dataset_flags_from_requires(branch.requires)``.
    Per-flag value here always wins over the YAML default — a YAML that left ``enable_bev``
    unset still works for a ground branch that requires ``bev_image``.
    """
    flags = dataset_flags_from_requires(branch.requires)
    for split_key in ("dataset", "val_dataset"):
        slot = raw.get(split_key)
        if slot is None:
            continue
        for flag_name, flag_value in flags.items():
            slot[flag_name] = flag_value


@dataclass
class TrainerConfig:
    epochs: int = 10
    batch_size: int = 2
    num_workers: int = 0
    learning_rate: float = 2e-4
    weight_decay: float = 0.0
    grad_clip: float | None = 5.0
    ckpt_dir: Path = field(default_factory=lambda: Path("checkpoints"))
    log_every_n_steps: int = 50
    val_every_n_epochs: int = 1
    val_every_n_steps: int | None = None  # if set, also validate every N training steps
    max_iters: int | None = None
    dry_run: bool = False
    loss_weights: dict[str, float] = field(default_factory=dict)
    tensorboard_dir: Path | None = None  # if set, SummaryWriter writes per-step + per-epoch scalars here
    device: str = "auto"  # "cuda", "cuda:N", "cpu", or "auto" (cuda if available else cpu)
    mixed_precision: bool = True  # autocast forward in fp16; halves activation memory on cuda


class BranchTrainer:
    """Base trainer. Subclasses (`GroundTrainer`, `AerialTrainer`) override ``run_phase`` hooks."""

    branch: Branch
    train_dataset: BaseDataset
    val_dataset: BaseDataset | None
    config: TrainerConfig

    def __init__(
        self,
        branch: Branch,
        train_dataset: BaseDataset,
        val_dataset: BaseDataset | None,
        config: TrainerConfig,
    ) -> None:
        self.branch = branch
        self.train_dataset = train_dataset
        self.val_dataset = val_dataset
        self.config = config
        self.device = self._resolve_device()
        self.branch.to(self.device)
        print(f"[trainer] device={self.device}", flush=True)
        self.optimizer: optim.Optimizer | None = None
        self._writer = self._build_writer()

    def _resolve_device(self) -> torch.device:
        """Resolve ``config.device`` to a concrete ``torch.device``.

        ``"auto"`` picks ``cuda`` when available and falls back to ``cpu`` — and prints which
        choice was made (silent CPU fallback on a CUDA-capable box was the bug that wasted
        a multi-hour run before this method existed).
        """
        spec = self.config.device
        if spec == "auto":
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")
        return torch.device(spec)

    def _build_writer(self):
        """Construct a ``torch.utils.tensorboard.SummaryWriter`` if ``tensorboard_dir`` is set.

        Returns ``None`` otherwise — every ``self._writer`` call site guards on this. The writer
        appends a timestamped subdirectory so successive runs don't overwrite each other in
        TensorBoard's UI.
        """
        if self.config.tensorboard_dir is None:
            return None
        import datetime as _dt

        from torch.utils.tensorboard import SummaryWriter

        run_dir = Path(self.config.tensorboard_dir) / _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        run_dir.mkdir(parents=True, exist_ok=True)
        print(f"[tensorboard] writing to {run_dir}", flush=True)
        return SummaryWriter(log_dir=str(run_dir))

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

    def build_optimizer(self) -> None:
        self.optimizer = optim.Adam(
            self.branch.parameters(),
            lr=self.config.learning_rate,
            weight_decay=self.config.weight_decay,
        )

    def compute_batch_losses(self, samples: list) -> dict[str, torch.Tensor]:
        """Get per-head losses for a batch.

        Prefers ``branch.compute_loss_batch(samples)`` (one backbone forward per batch) when
        available; otherwise falls back to per-sample iteration with mean reduction.
        """
        compute_batch = getattr(self.branch, "compute_loss_batch", None)
        if callable(compute_batch):
            return compute_batch(samples)
        per_sample: dict[str, torch.Tensor] = {}
        for s in samples:
            head_losses = self.branch.compute_loss(s)
            for k, v in head_losses.items():
                per_sample[k] = per_sample.get(k, 0.0) + v
        n = max(len(samples), 1)
        return {k: v / n for k, v in per_sample.items()}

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
        """Hard-fail if the dataset isn't populating fields the branch declared it needs.

        Pulls one sample from ``train_dataset`` and checks every field listed in
        ``branch.requires`` is actually populated (not the empty fallback). Raises ``ValueError``
        before the first batch — refuses to silently train on empty data.
        """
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

    def fit(self) -> None:
        self._validate_sample_against_requires()
        train_loader, val_loader = self.build_loaders()
        if self.optimizer is None:
            self.build_optimizer()

        amp_enabled = self.config.mixed_precision and self.device.type == "cuda"
        scaler = torch.amp.GradScaler("cuda", enabled=amp_enabled)
        if amp_enabled:
            print("[trainer] mixed_precision=fp16 (autocast on)", flush=True)

        global_step = 0
        try:
            for epoch in range(self.config.epochs):
                self.branch.train()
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
                        torch.nn.utils.clip_grad_norm_(self.branch.parameters(), self.config.grad_clip)
                    scaler.step(self.optimizer)
                    scaler.update()

                    global_step += 1
                    progress.set_postfix(loss=f"{loss.item():.4f}", step=global_step)
                    self._log_train_step(global_step, epoch, loss, head_losses)
                    if (
                        self.config.val_every_n_steps is not None
                        and val_loader is not None
                        and global_step % self.config.val_every_n_steps == 0
                    ):
                        self._run_validation(val_loader, epoch, global_step)
                        self.branch.train()  # validate() flipped to eval; restore
                    if self.config.max_iters is not None and global_step >= self.config.max_iters:
                        progress.close()
                        self._save_all_heads(epoch=epoch, step=global_step)
                        return

                progress.close()
                if val_loader is not None and (epoch + 1) % self.config.val_every_n_epochs == 0:
                    self._run_validation(val_loader, epoch, global_step)
                self._save_all_heads(epoch=epoch, step=global_step)
        finally:
            if self._writer is not None:
                self._writer.flush()
                self._writer.close()

    def _run_validation(self, val_loader: DataLoader, epoch: int, global_step: int) -> None:
        """Run ``validate()`` and emit its metrics to stdout + TensorBoard.

        Called both at end-of-epoch (always) and every ``val_every_n_steps`` (if configured).
        Centralizing here means the two call sites can't drift in what they emit. ``validate()``
        flips the branch to ``eval`` mode; the caller is responsible for flipping back to
        ``train`` if mid-epoch.

        Stdout shows only the macro summary (loss / pr / re / f1 + topology macros) — full
        per-kind detail goes to TensorBoard. Use ``tqdm.write`` so the line appears above the
        active progress bar without clobbering it.
        """
        metrics = self.validate(val_loader)
        if not metrics:
            return
        if self._writer is not None:
            for k, v in metrics.items():
                self._writer.add_scalar(k, v, global_step)
            self._writer.flush()
        # Stdout summary — totals/macros only.
        loss_keys = [k for k in metrics if k.startswith("val_loss/")]
        loss_mean = sum(metrics[k] for k in loss_keys) / len(loss_keys) if loss_keys else 0.0
        f1_macro = metrics.get("val_f1/macro", 0.0)
        topo_f1 = metrics.get("val_f1/topology_macro", 0.0)
        tqdm.write(
            f"  [val] step={global_step} epoch={epoch} "
            f"loss={loss_mean:.4f} f1_macro={f1_macro:.4f} f1_topology_macro={topo_f1:.4f}",
            file=sys.stderr,
        )

    def _log_train_step(
        self,
        global_step: int,
        epoch: int,
        total_loss: torch.Tensor,
        head_losses: dict[str, torch.Tensor],
    ) -> None:
        """Per-step TensorBoard scalars (cheap, every step) + occasional stdout summary.

        TensorBoard receives full per-head detail every step. Stdout, gated by
        ``log_every_n_steps``, shows only the total — per-head numbers belong in TensorBoard's
        rich UI, not in a console log line that the tqdm progress bar already shows the same
        ``loss=`` value for. ``tqdm.write`` is used so the line slots above the active progress
        bar without clobbering it.
        """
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

    def validate(self, val_loader: DataLoader) -> dict[str, float]:
        """Per-head val loss + per-``kind`` precision / recall / F1 across the val set.

        Loss is averaged per-batch; the geometric metrics are computed per-sample (one
        ``branch.forward(sample)`` call yielding ``MapElement`` predictions) and averaged
        across samples via :func:`training.metrics.aggregate_metric_dicts`. Topology-edge
        metrics are namespaced under a ``topology_<relation_type>`` key so they don't collide
        with per-class line / polygon kinds.

        Returned keys:
        - ``val_loss/<head>`` — mean per-head loss
        - ``val_pr/<kind>`` / ``val_re/<kind>`` / ``val_f1/<kind>`` — per-class metric
        - ``val_pr/topology_<relation_type>`` / ``val_re/...`` / ``val_f1/...`` — per-edge metric
        """
        self.branch.eval()
        loss_sums: dict[str, float] = {}
        n_loss_batches = 0
        per_sample_metrics: list[dict[str, float]] = []
        gt_kind_counts: Counter[str] = Counter()
        with torch.no_grad():
            for batch in val_loader:
                if not batch["has_gt"]:
                    continue
                samples = batch["samples"]
                head_losses = self.compute_batch_losses(samples)
                for k, v in head_losses.items():
                    loss_sums[k] = loss_sums.get(k, 0.0) + float(v.item())
                n_loss_batches += 1
                for sample in samples:
                    preds = self.branch.forward(sample)
                    per_sample_metrics.append(
                        compute_per_sample_metrics(preds, sample.gt_elements or [])
                    )
                    for el in sample.gt_elements or []:
                        if el.element_type in (ElementType.MARKING_LINE, ElementType.MARKING_POLYGON, ElementType.CURB):
                            gt_kind_counts[el.kind or el.element_type.value] += 1
                        elif el.element_type is ElementType.RELATION:
                            rel_type = (el.attributes or {}).get("relation_type")
                            if rel_type is not None:
                                gt_kind_counts[f"topology_{rel_type}"] += 1

        out: dict[str, float] = {}
        if n_loss_batches > 0:
            for k, v in loss_sums.items():
                out[f"val_loss/{k}"] = v / n_loss_batches
        for k, v in aggregate_metric_dicts(per_sample_metrics).items():
            out[f"val_{k}"] = v
        # GT counts per kind — match what evaluate.py prints + the baseline doc tables.
        for kind, count in gt_kind_counts.items():
            out[f"val_gt_count/{kind}"] = float(count)
        # Macro aggregates — single summary scalars matching the "mean F1 across kinds" + "mean
        # topology F1" lines in docs/baselines/phase_<N>.md. Easier to spot regressions over
        # epochs than scrolling through per-kind plots.
        for prefix in ("val_pr", "val_re", "val_f1"):
            kind_keys = [k for k in out if k.startswith(f"{prefix}/") and not k.startswith(f"{prefix}/topology_")]
            if kind_keys:
                out[f"{prefix}/macro"] = sum(out[k] for k in kind_keys) / len(kind_keys)
            topo_keys = [k for k in out if k.startswith(f"{prefix}/topology_") and k != f"{prefix}/topology_macro"]
            if topo_keys:
                out[f"{prefix}/topology_macro"] = sum(out[k] for k in topo_keys) / len(topo_keys)
        return out

    def _save_all_heads(self, *, epoch: int, step: int) -> None:
        for head_name, head in self.branch.heads.items():
            save_checkpoint(
                head,
                self.config.ckpt_dir,
                branch=self.branch.name,
                head=head_name,
                metadata={"epoch": epoch, "step": step},
            )


__all__ = [
    "BranchTrainer",
    "TrainerConfig",
    "apply_requires_to_dataset_configs",
    "dataset_flags_from_requires",
]
