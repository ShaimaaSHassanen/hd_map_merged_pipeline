"""``BranchTrainer.validate(subset_size=N)`` and ``_run_validation`` scalar re-tagging.

PR-4 added tiered validation: a cheap subset run every N steps, plus a full run on epoch
boundaries. Subset scalars must land under ``val_subset/*`` so they don't poison the
canonical ``val/*`` series the baseline doc reads.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from _fixtures import empty_pc, pose
from branches.base import Branch
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.collate import collate_samples
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


class _PerfectBranch(Branch):
    """Branch whose ``forward`` echoes ``sample.gt_elements`` verbatim — every metric is 1.0."""

    name = "stub"

    def __init__(self) -> None:
        super().__init__()
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        return torch.zeros(1)

    def forward(self, sample: Sample) -> list[MapElement]:
        return list(sample.gt_elements or [])

    def compute_loss(self, sample: Sample):
        return {"stub_head": torch.zeros((), requires_grad=True)}

    def compute_loss_batch(self, samples):
        return {"stub_head": torch.zeros((), requires_grad=True) + self._param.sum() * 0.0}


def _line_sample() -> Sample:
    pts = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]], dtype=np.float64)
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.MARKING_LINE,
                geometry=Polyline3D(points=pts),
                attributes={"kind": "solid"},
            )
        ],
    )


def test_validate_with_subset_size_caps_samples(tmp_path):
    """``subset_size=2`` reads at most 2 samples even when the loader has more.

    Verified via the per-class GT count: subset run sees ≤ 2 samples, so
    ``val_gt_count/solid`` never exceeds 2.0. The full run sees 5.
    """
    branch = _PerfectBranch()
    samples = [_line_sample() for _ in range(5)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=samples,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
    )
    subset = trainer.validate(loader, subset_size=2)
    full = trainer.validate(loader, subset_size=None)
    assert subset["val_gt_count/solid"] == 2.0
    assert full["val_gt_count/solid"] == 5.0


def test_run_validation_retags_subset_scalars(tmp_path):
    """``_run_validation(scalar_prefix='val_subset')`` writes scalars under ``val_subset/*`` to TB.

    The trainer's writer is captured via a recording stub so we can assert exact tag names
    without depending on a tfevents-file parser.
    """
    branch = _PerfectBranch()
    samples = [_line_sample() for _ in range(3)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=samples,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
    )

    recorded: list[tuple[str, float, int]] = []

    class _Recorder:
        def add_scalar(self, tag, value, step):
            recorded.append((tag, float(value), int(step)))

        def flush(self):
            pass

    trainer._writer = _Recorder()

    trainer._run_validation(loader, epoch=0, global_step=10, subset_size=2, scalar_prefix="val_subset")
    subset_tags = {t for t, _, _ in recorded}
    assert any(tag.startswith("val_subset/") for tag in subset_tags)
    assert not any(tag.startswith("val/") and not tag.startswith("val_subset/") for tag in subset_tags)

    recorded.clear()
    trainer._run_validation(loader, epoch=0, global_step=20, subset_size=None, scalar_prefix="val")
    full_tags = {t for t, _, _ in recorded}
    assert any(tag.startswith("val/") for tag in full_tags)
    assert not any(tag.startswith("val_subset/") for tag in full_tags)


def test_run_validation_returns_canonical_keys_for_best_tracker(tmp_path):
    """``_run_validation`` returns the canonical ``val_*`` keyed dict so the best-tracker
    can read ``val_f1/macro`` regardless of subset / full origin.
    """
    branch = _PerfectBranch()
    samples = [_line_sample() for _ in range(2)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=samples,
        config=TrainerConfig(device="cpu", tensorboard_dir=None, ckpt_dir=tmp_path / "ckpt"),
    )
    full_metrics = trainer._run_validation(loader, epoch=0, global_step=0, subset_size=None, scalar_prefix="val")
    subset_metrics = trainer._run_validation(loader, epoch=0, global_step=1, subset_size=1, scalar_prefix="val_subset")
    assert "val_f1/macro" in full_metrics
    assert "val_f1/macro" in subset_metrics  # canonical key, not retagged
