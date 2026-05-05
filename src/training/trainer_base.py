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
                if global_step % self.config.log_every_n_steps == 0:
                    parts = " ".join(f"{k}={v.item():.4f}" for k, v in head_losses.items())
                    print(f"step={global_step} epoch={epoch} loss={loss.item():.4f} {parts}", flush=True)
                if self.config.max_iters is not None and global_step >= self.config.max_iters:
                    self._save_all_heads(epoch=epoch, step=global_step)
                    return

            if val_loader is not None and (epoch + 1) % self.config.val_every_n_epochs == 0:
                metrics = self.validate(val_loader)
                if metrics:
                    summary = " ".join(f"{k}={v:.4f}" for k, v in metrics.items())
                    print(f"epoch={epoch} val {summary}", flush=True)
            self._save_all_heads(epoch=epoch, step=global_step)

    def validate(self, val_loader: DataLoader) -> dict[str, float]:
        """Default validation: per-head val loss averaged across the val set.

        Concrete subclasses can override to add F1 / IoU metrics (those need GT-vs-prediction
        matching that is branch-specific).
        """
        self.branch.eval()
        sums: dict[str, float] = {}
        n_batches = 0
        with torch.no_grad():
            for batch in val_loader:
                if not batch["has_gt"]:
                    continue
                head_losses = self.compute_batch_losses(batch["samples"])
                for k, v in head_losses.items():
                    sums[k] = sums.get(k, 0.0) + float(v.item())
                n_batches += 1
        if n_batches == 0:
            return {}
        return {f"val_loss/{k}": v / n_batches for k, v in sums.items()}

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
