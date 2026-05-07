"""``BranchTrainer._resolve_device`` + the ``branch.to(device)`` call in ``__init__``.

Verifies device-resolution semantics and that the branch's params actually land on the
chosen device. ``"auto"`` picks cuda when available else cpu — both branches are exercised
in one test (``expected`` adapts to the host).
"""
from __future__ import annotations

import torch

from _fixtures import make_stub_branch
from training.trainer_base import BranchTrainer, TrainerConfig


def test_explicit_cpu_and_auto_device_resolution():
    """``device='cpu'`` forces CPU; ``device='auto'`` resolves to the available backend.

    Both modes must move the branch's parameters onto the chosen device — silent CPU fallback
    on a CUDA-capable box was the bug that motivated ``_resolve_device`` in the first place.
    """
    cpu_branch = make_stub_branch(head_name=None)
    cpu_trainer = BranchTrainer(
        branch=cpu_branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu"),
    )
    assert cpu_trainer.device.type == "cpu"
    assert next(cpu_branch.parameters()).device.type == "cpu"

    auto_branch = make_stub_branch(head_name=None)
    auto_trainer = BranchTrainer(
        branch=auto_branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="auto"),
    )
    expected = "cuda" if torch.cuda.is_available() else "cpu"
    assert auto_trainer.device.type == expected
    assert next(auto_branch.parameters()).device.type == expected
