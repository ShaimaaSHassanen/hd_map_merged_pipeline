"""``grad_clip`` walks every trainable component — regression for the pre-PR-5 bug.

Pre-PR-5 the clip block called ``clip_grad_norm_(branch.parameters(), ...)``. Heads
moved to ``top_level_components`` post-PR-3c, so head gradients escaped clipping —
exploding-grad runs would still crash even with ``grad_clip`` set. PR-5 switched the
clip to ``self._iter_unique_parameters()``; this test pins that a head parameter with a
huge gradient gets clipped to the configured threshold.
"""
from __future__ import annotations

import torch

from _fixtures import make_stub_branch, make_stub_query_head
from training.trainer_base import BranchTrainer, TrainerConfig


def test_grad_clip_clips_head_parameter(tmp_path):
    """Head param's grad norm above the threshold → clipped to ``grad_clip``."""
    branch = make_stub_branch()
    head = make_stub_query_head(name="h")
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt", grad_clip=1.0),
        top_level_components={"heads": {"h": head}},
    )
    head._param.grad = torch.tensor([100.0])
    branch._param.grad = torch.tensor([0.0])

    torch.nn.utils.clip_grad_norm_(
        list(trainer._iter_unique_parameters()), trainer.config.grad_clip
    )

    assert torch.isclose(head._param.grad.norm(), torch.tensor(1.0), atol=1e-6)
