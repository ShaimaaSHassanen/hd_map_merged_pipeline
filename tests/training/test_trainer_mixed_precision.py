"""``BranchTrainer.fit()`` honors ``mixed_precision`` only when the device is cuda.

A CPU run with ``mixed_precision=True`` must bypass autocast cleanly — no errors, training
step still happens. Verified by running ``fit()`` with ``max_iters=1`` and confirming the
checkpoint was written.
"""
from __future__ import annotations

import numpy as np

from _fixtures import empty_pc, make_stub_branch, make_stub_query_head, pose
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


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
    branch = make_stub_branch()
    head = make_stub_query_head(name="stub_head", loss_value=1.0)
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
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=None,
        config=cfg,
        top_level_components={"heads": {"stub_head": head}},
    )
    trainer.fit()  # must not raise
    assert (tmp_path / "ckpt" / "heads" / "stub_head.pt").exists()
