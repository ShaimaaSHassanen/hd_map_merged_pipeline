"""Modality-dropout dispatch — heads degrade onto the available subset of their ``attend_to``.

The trainer's dispatch path:

1. A branch contributes to ``features_per_branch`` only when every sample in the batch
   has the fields the branch declares in ``Branch.requires``.
2. A head's ``compute_loss`` is called only when at least one of its ``attend_to``
   modalities is present in ``features_per_branch``.
3. Heads with ``attend_to=["ground", "camera"]`` running on a ground-only sample attend
   to ground alone — :meth:`QueryHead.attended_modalities` returns the intersection.
"""
from __future__ import annotations

import numpy as np
import torch

from _fixtures import empty_pc, make_stub_branch, make_stub_query_head, pose
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig, _branch_runnable_on


def _bev_sample() -> Sample:
    """Sample with populated BEV (non-zero pixels) — passes ``has_field('bev_image')``."""
    bev = np.random.default_rng(0).integers(1, 256, size=(4, 4, 3), dtype=np.uint8)
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=[],
    )


def _no_bev_sample() -> Sample:
    """Sample with ``bev_image=None`` — fails ``has_field('bev_image')``."""
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=None,
        gt_elements=[],
    )


def test_branch_runnable_on_returns_true_when_required_fields_populated():
    branch = make_stub_branch(requires=["bev_image"])
    assert _branch_runnable_on(branch, [_bev_sample(), _bev_sample()]) is True


def test_branch_runnable_on_returns_false_when_any_sample_lacks_field():
    branch = make_stub_branch(requires=["bev_image"])
    samples = [_bev_sample(), _no_bev_sample()]
    assert _branch_runnable_on(branch, samples) is False


def test_branch_runnable_on_returns_false_for_empty_samples():
    branch = make_stub_branch(requires=["bev_image"])
    assert _branch_runnable_on(branch, []) is False


def test_attended_modalities_returns_intersection_with_features_per_branch():
    """A multi-modal head attends to the subset of its ``attend_to`` actually present."""
    head = make_stub_query_head(attend_to=["ground", "camera"])
    features = {"ground": torch.zeros(1, 4, 4, 4)}
    assert head.attended_modalities(features) == ["ground"]


def test_attended_modalities_returns_empty_when_no_overlap():
    head = make_stub_query_head(attend_to=["aerial"])
    features = {"ground": torch.zeros(1, 4, 4, 4)}
    assert head.attended_modalities(features) == []


def test_compute_batch_losses_skips_head_with_empty_intersection(tmp_path):
    """Head whose ``attend_to`` doesn't overlap available modalities is silently skipped."""
    branch = make_stub_branch(modality="ground", requires=["bev_image"])
    ground_head = make_stub_query_head(name="ground_head", loss_value=1.0, attend_to=["ground"])
    aerial_head = make_stub_query_head(name="aerial_only", loss_value=1.0, attend_to=["aerial"])
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"ground_head": ground_head, "aerial_only": aerial_head}},
    )
    losses = trainer.compute_batch_losses([_bev_sample()])
    assert "ground_head" in losses
    assert "aerial_only" not in losses


def test_compute_batch_losses_returns_empty_when_branch_skipped(tmp_path):
    """Sample lacking branch's required field → no features → all heads skipped."""
    branch = make_stub_branch(modality="ground", requires=["bev_image"])
    head = make_stub_query_head(name="h", loss_value=1.0, attend_to=["ground"])
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"h": head}},
    )
    losses = trainer.compute_batch_losses([_no_bev_sample()])
    assert losses == {}


def test_predict_one_sample_skips_head_with_no_attended_modality(tmp_path):
    """Inference path mirrors the loss-side dispatch — skip heads with empty intersection."""
    branch = make_stub_branch(modality="ground", requires=["bev_image"])
    aerial_head = make_stub_query_head(
        name="aerial_only", attend_to=["aerial"], predict_gt=True
    )
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"aerial_only": aerial_head}},
    )
    elements = trainer._predict_one_sample(_bev_sample())
    assert elements == []
