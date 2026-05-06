"""Common trainer plumbing — DataLoader / optimizer / loop / checkpointing.

Subclasses add branch-specific phases (MAE pre-train, weakly-supervised stage, knowledge
distillation). The supervised path uses ``branch.compute_loss_batch(samples)`` when the branch
exposes it (true-batched forward — one backbone pass per batch); otherwise falls back to a
per-sample loop. ``--dry-run`` short-circuits before the model forward so the surrounding
plumbing (DataLoader, optimizer, ckpt paths) can be smoke-tested.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import torch
from torch import optim
from torch.utils.data import DataLoader

from branches.base import Branch
from data.collate import collate_samples
from data.datasets.base import BaseDataset
from training.checkpoints import save_checkpoint
from training.metrics import aggregate_metric_dicts, compute_per_sample_metrics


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
    max_iters: int | None = None
    dry_run: bool = False
    loss_weights: dict[str, float] = field(default_factory=dict)
    tensorboard_dir: Path | None = None  # if set, SummaryWriter writes per-step + per-epoch scalars here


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
        self.optimizer: optim.Optimizer | None = None
        self._writer = self._build_writer()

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

    def fit(self) -> None:
        train_loader, val_loader = self.build_loaders()
        if self.optimizer is None:
            self.build_optimizer()

        global_step = 0
        try:
            for epoch in range(self.config.epochs):
                self.branch.train()
                for batch in train_loader:
                    if self.config.dry_run:
                        return
                    samples = batch["samples"]
                    head_losses = self.compute_batch_losses(samples)
                    loss = self.weighted_total(head_losses)

                    self.optimizer.zero_grad()
                    loss.backward()
                    if self.config.grad_clip is not None:
                        torch.nn.utils.clip_grad_norm_(self.branch.parameters(), self.config.grad_clip)
                    self.optimizer.step()

                    global_step += 1
                    self._log_train_step(global_step, epoch, loss, head_losses)
                    if self.config.max_iters is not None and global_step >= self.config.max_iters:
                        self._save_all_heads(epoch=epoch, step=global_step)
                        return

                if val_loader is not None and (epoch + 1) % self.config.val_every_n_epochs == 0:
                    metrics = self.validate(val_loader)
                    if metrics:
                        summary = " ".join(f"{k}={v:.4f}" for k, v in metrics.items())
                        print(f"epoch={epoch} val {summary}", flush=True)
                        if self._writer is not None:
                            for k, v in metrics.items():
                                self._writer.add_scalar(k, v, global_step)
                self._save_all_heads(epoch=epoch, step=global_step)
        finally:
            if self._writer is not None:
                self._writer.flush()
                self._writer.close()

    def _log_train_step(
        self,
        global_step: int,
        epoch: int,
        total_loss: torch.Tensor,
        head_losses: dict[str, torch.Tensor],
    ) -> None:
        """Stdout + (optional) TensorBoard scalars for one training step.

        Stdout cadence is gated by ``log_every_n_steps``; TensorBoard logs every step (it's
        cheap and the UI's smoothing handles density).
        """
        if self._writer is not None:
            self._writer.add_scalar("train/loss/total", float(total_loss.item()), global_step)
            for name, value in head_losses.items():
                self._writer.add_scalar(f"train/loss/{name}", float(value.item()), global_step)
            if self.optimizer is not None:
                lr = self.optimizer.param_groups[0].get("lr", 0.0)
                self._writer.add_scalar("train/lr", float(lr), global_step)
        if global_step % self.config.log_every_n_steps == 0:
            parts = " ".join(f"{k}={v.item():.4f}" for k, v in head_losses.items())
            print(
                f"step={global_step} epoch={epoch} loss={total_loss.item():.4f} {parts}",
                flush=True,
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

        out: dict[str, float] = {}
        if n_loss_batches > 0:
            for k, v in loss_sums.items():
                out[f"val_loss/{k}"] = v / n_loss_batches
        for k, v in aggregate_metric_dicts(per_sample_metrics).items():
            out[f"val_{k}"] = v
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


__all__ = ["BranchTrainer", "TrainerConfig"]
