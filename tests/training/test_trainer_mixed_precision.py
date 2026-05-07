"""``BranchTrainer.fit()`` honors ``mixed_precision`` only when the device is cuda.

A CPU run with ``mixed_precision=True`` must bypass autocast cleanly — no errors, training
step still happens. Verified by running ``fit()`` with ``max_iters=1`` and confirming the
checkpoint was written.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import Branch
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


class _StubBranch(Branch):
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


def test_mixed_precision_true_on_cpu_bypasses_autocast(tmp_path):
    """``mixed_precision=True`` + ``device='cpu'``: fit() runs cleanly, no autocast errors.

    The autocast wrapper is gated on ``device.type == 'cuda'``; any exercise of the wrapper
    on CPU would raise. Successful checkpoint write proves the training step actually executed.
    """
    branch = _StubBranch()
    samples = [_bare_sample()]
    cfg = TrainerConfig(
        epochs=1,
        batch_size=1,
        max_iters=1,
        device="cpu",
        mixed_precision=True,
        ckpt_dir=tmp_path / "ckpt",
        log_every_n_steps=1,
    )
    # PR-4: heads are top-level components — register the stub_head module via
    # ``top_level_components`` so the trainer saves it under ``ckpt/heads/stub_head.pt``.
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=None,
        config=cfg,
        top_level_components={"heads": {"stub_head": branch.heads["stub_head"]}},
    )
    trainer.fit()  # must not raise
    assert (tmp_path / "ckpt" / "heads" / "stub_head.pt").exists()
