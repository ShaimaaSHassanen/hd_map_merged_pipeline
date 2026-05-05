"""Common trainer plumbing — DataLoader / optimizer / loop / checkpointing.

Subclasses add branch-specific phases (MAE pre-train, weakly-supervised stage, knowledge
distillation). The model-forward step routes through ``branch.compute_loss`` which is currently
``NotImplementedError`` — `--dry-run` short-circuits before that point so the surrounding
plumbing can be smoke-tested.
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
    num_workers: int = 0  # safer default for development; bump for real training
    learning_rate: float = 2e-4
    weight_decay: float = 0.0
    grad_clip: float | None = 5.0
    ckpt_dir: Path = field(default_factory=lambda: Path("checkpoints"))
    log_every_n_steps: int = 50
    val_every_n_epochs: int = 1
    max_iters: int | None = None  # cap for smoke tests; None = full epoch loop
    dry_run: bool = False  # if True, bail before model forward (used by training smoke tests)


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

    def fit(self) -> None:
        train_loader, val_loader = self.build_loaders()
        if self.optimizer is None:
            self.build_optimizer()

        global_step = 0
        for epoch in range(self.config.epochs):
            self.branch.train()
            for batch in train_loader:
                samples = batch["samples"]
                # Per-sample loop (point clouds are ragged); the underlying model is expected to
                # internally batch what it can (BEV stack is already batched in batch["bev_image"]).
                losses_total: dict[str, torch.Tensor] = {}
                for sample in samples:
                    if self.config.dry_run:
                        return  # plumbing smoke — bail before the NotImplementedError
                    head_losses = self.branch.compute_loss(sample)
                    for k, v in head_losses.items():
                        losses_total[k] = losses_total.get(k, 0.0) + v
                loss = sum(losses_total.values()) / max(len(samples), 1)

                self.optimizer.zero_grad()
                loss.backward()
                if self.config.grad_clip is not None:
                    torch.nn.utils.clip_grad_norm_(self.branch.parameters(), self.config.grad_clip)
                self.optimizer.step()

                global_step += 1
                if self.config.max_iters is not None and global_step >= self.config.max_iters:
                    self._save_all_heads(epoch=epoch, step=global_step)
                    return

            if val_loader is not None and (epoch + 1) % self.config.val_every_n_epochs == 0:
                self.validate(val_loader)
            self._save_all_heads(epoch=epoch, step=global_step)

    def validate(self, val_loader: DataLoader) -> dict[str, float]:
        self.branch.eval()
        # Real validation runs `evaluate.py` metrics (RE/PR/F1) against GT. Stub for now —
        # subclasses override.
        return {}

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
