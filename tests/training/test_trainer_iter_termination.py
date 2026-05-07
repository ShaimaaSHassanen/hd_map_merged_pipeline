"""``BranchTrainer.fit()`` — iter-based termination + ``save_every_n_steps`` periodic saves.

PR-4 made ``max_iters`` the primary stop condition (``epochs`` defaults to a 10_000 sentinel
so it rarely fires first). ``save_every_n_steps`` is the periodic-snapshot knob — every N
steps the trainer writes the latest ``.pt`` for every component.

Both are exercised against an unbounded sample loader (``epochs`` set very high) so the only
thing that can stop the loop is ``max_iters`` itself.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import Branch
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


class _CountingBranch(Branch):
    """Branch that returns a parameter-driven scalar loss so backward passes do real work."""

    name = "stub"

    def __init__(self) -> None:
        super().__init__()
        self.heads["stub_head"] = nn.Linear(1, 1)

    def forward_features(self, sample: Sample) -> torch.Tensor:
        return torch.zeros(1)

    def compute_loss(self, sample: Sample):
        return {"stub_head": (self.heads["stub_head"].weight ** 2).sum()}

    def compute_loss_batch(self, samples):
        return {"stub_head": (self.heads["stub_head"].weight ** 2).sum()}


def _bare_sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=[],
    )


def test_max_iters_terminates_before_epoch_boundary(tmp_path):
    """``max_iters=3`` returns after step 3 even though ``epochs`` allows many more.

    Pre-PR-4 the loop only stopped at the epoch boundary; PR-4 added a per-step check that
    closes the progress bar and saves the final components on exit.
    """
    branch = _CountingBranch()
    samples = [_bare_sample() for _ in range(50)]  # plenty of iterations available
    cfg = TrainerConfig(
        epochs=10_000,
        batch_size=1,
        max_iters=3,
        device="cpu",
        mixed_precision=False,
        ckpt_dir=tmp_path / "ckpt",
        log_every_n_steps=100,
    )
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=None,
        config=cfg,
        top_level_components={"heads": {"stub_head": branch.heads["stub_head"]}},
    )
    trainer.fit()  # must return — not hang on epochs=10_000

    # Final-snapshot save is part of the iter-termination contract.
    assert (tmp_path / "ckpt" / "heads" / "stub_head.pt").exists()


def test_save_every_n_steps_invokes_save_at_each_boundary(tmp_path, monkeypatch):
    """``save_every_n_steps=2`` with ``max_iters=4`` triggers a save at steps 2 and 4.

    All saves target the same path so the on-disk artifact only reflects the latest write;
    we observe the periodic-save contract by counting calls to ``_save_all_components``
    instead. Step 4 is also where iter-termination fires its final save → 2 invocations.
    """
    branch = _CountingBranch()
    samples = [_bare_sample() for _ in range(20)]
    cfg = TrainerConfig(
        epochs=10_000,
        batch_size=1,
        max_iters=4,
        save_every_n_steps=2,
        learning_rate=1e-1,
        device="cpu",
        mixed_precision=False,
        ckpt_dir=tmp_path / "ckpt",
        log_every_n_steps=100,
    )
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=None,
        config=cfg,
        top_level_components={"heads": {"stub_head": branch.heads["stub_head"]}},
    )

    save_steps: list[int] = []
    real_save = trainer._save_all_components

    def _spy(*, epoch: int, step: int) -> None:
        save_steps.append(step)
        real_save(epoch=epoch, step=step)

    monkeypatch.setattr(trainer, "_save_all_components", _spy)
    trainer.fit()

    # Periodic saves at step 2 and the final save at step 4 (which also triggers
    # save_every_n_steps boundary — but the periodic check fires before the iter-stop check
    # in the loop, so step 4 is logged once by the periodic branch and once by the
    # iter-termination branch).
    assert 2 in save_steps
    assert 4 in save_steps
    assert (tmp_path / "ckpt" / "heads" / "stub_head.pt").exists()
