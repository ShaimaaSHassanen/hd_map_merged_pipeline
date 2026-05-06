"""``BranchTrainer._resolve_device`` + the ``branch.to(device)`` call in ``__init__``.

Verifies device-resolution semantics and that the branch's params actually land on the
chosen device. ``"auto"`` picks cuda when available else cpu — both branches are exercised
in one test (``expected`` adapts to the host).
"""
from __future__ import annotations

import torch
from torch import nn

from branches.base import Branch
from core.element import MapElement
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


class _StubBranch(Branch):
    name = "stub"

    def __init__(self) -> None:
        super().__init__(enabled_heads=["stub_head"])
        self._param = nn.Parameter(torch.zeros(1))

    def forward(self, sample: Sample) -> list[MapElement]:
        return list(sample.gt_elements or [])

    def compute_loss(self, sample: Sample):
        return {"stub_head": torch.zeros((), requires_grad=True)}


def test_explicit_cpu_and_auto_device_resolution():
    """``device='cpu'`` forces CPU; ``device='auto'`` resolves to the available backend.

    Both modes must move the branch's parameters onto the chosen device — silent CPU fallback
    on a CUDA-capable box was the bug that motivated ``_resolve_device`` in the first place.
    """
    cpu_branch = _StubBranch()
    cpu_trainer = BranchTrainer(
        branch=cpu_branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu"),
    )
    assert cpu_trainer.device.type == "cpu"
    assert next(cpu_branch.parameters()).device.type == "cpu"

    auto_branch = _StubBranch()
    auto_trainer = BranchTrainer(
        branch=auto_branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="auto"),
    )
    expected = "cuda" if torch.cuda.is_available() else "cpu"
    assert auto_trainer.device.type == expected
    assert next(auto_branch.parameters()).device.type == expected
