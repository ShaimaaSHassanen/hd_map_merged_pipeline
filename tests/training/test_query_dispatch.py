"""``BranchTrainer.compute_batch_losses`` — feature-centric dispatch (PR-5).

Locks in the load-bearing properties of the new dispatch path:

1. ``branch.forward_features_batch`` is called **exactly once** per batch — every head
   shares the same feature tensor (one backbone forward, fan-out per head).
2. Each registered head's ``compute_loss(features_per_branch, samples)`` receives a dict
   keyed by ``branch.modality`` (``"ground"`` for the stub).
3. The returned dict is keyed by ``head.name`` so ``TrainerConfig.loss_weights`` and
   TensorBoard scalars resolve cleanly.
4. Empty ``top_level_components["heads"]`` returns an empty dict (no errors, no spurious
   backbone forward).
"""
from __future__ import annotations

import numpy as np
import torch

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


def test_compute_batch_losses_calls_forward_features_batch_exactly_once(monkeypatch, tmp_path):
    """Spy on ``branch.forward_features_batch`` to verify the trainer fans out from a single call."""
    branch = make_stub_branch()
    head_a = make_stub_query_head(name="head_a", loss_value=1.0)
    head_b = make_stub_query_head(name="head_b", loss_value=2.0)

    real_forward_batch = branch.forward_features_batch
    call_count = {"n": 0}

    def _spy(samples):
        call_count["n"] += 1
        return real_forward_batch(samples)

    monkeypatch.setattr(branch, "forward_features_batch", _spy)

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"head_a": head_a, "head_b": head_b}},
    )
    losses = trainer.compute_batch_losses([_bare_sample(), _bare_sample()])
    assert call_count["n"] == 1


def test_compute_batch_losses_keys_by_head_name(tmp_path):
    """Returned dict uses ``head.name`` keys — matching ``TrainerConfig.loss_weights`` lookups."""
    branch = make_stub_branch()
    head_a = make_stub_query_head(name="head_a", loss_value=1.0)
    head_b = make_stub_query_head(name="head_b", loss_value=2.0)

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"head_a": head_a, "head_b": head_b}},
    )
    losses = trainer.compute_batch_losses([_bare_sample()])
    assert set(losses.keys()) == {"head_a", "head_b"}
    assert torch.isclose(losses["head_a"], torch.tensor(1.0))
    assert torch.isclose(losses["head_b"], torch.tensor(2.0))


def test_compute_batch_losses_passes_features_keyed_by_branch_modality(monkeypatch, tmp_path):
    """Heads receive ``features_per_branch`` keyed by ``branch.modality`` (``"ground"`` for the stub)."""
    branch = make_stub_branch(modality="ground")
    received: list[list[str]] = []

    head = make_stub_query_head(name="recorder", loss_value=0.5)
    real_loss = head.compute_loss

    def _spy(features_per_branch, samples):
        received.append(sorted(features_per_branch.keys()))
        return real_loss(features_per_branch, samples)

    monkeypatch.setattr(head, "compute_loss", _spy)

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"recorder": head}},
    )
    trainer.compute_batch_losses([_bare_sample()])
    assert received == [["ground"]]


def test_compute_batch_losses_with_no_heads_returns_empty_dict(monkeypatch, tmp_path):
    """No registered heads → empty losses dict, no backbone forward."""
    branch = make_stub_branch()
    real_forward_batch = branch.forward_features_batch
    call_count = {"n": 0}

    def _spy(samples):
        call_count["n"] += 1
        return real_forward_batch(samples)

    monkeypatch.setattr(branch, "forward_features_batch", _spy)

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {}},
    )
    losses = trainer.compute_batch_losses([_bare_sample()])
    assert losses == {}
    assert call_count["n"] == 0


def test_compute_batch_losses_with_empty_samples_returns_empty_dict(tmp_path):
    """Empty samples list short-circuits to ``{}`` — no backbone forward."""
    branch = make_stub_branch()
    head = make_stub_query_head(name="stub_head", loss_value=1.0)

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"stub_head": head}},
    )
    losses = trainer.compute_batch_losses([])
    assert losses == {}
