"""``BranchTrainer._iter_unique_parameters`` — dedup pin.

Both ``build_optimizer`` and ``fit()``'s ``grad_clip`` block walk this iterator. If a
top-level head and the branch share a tensor (rare but legal — Phase 4 cross-modal heads
may register the same fusion module under multiple slots), the optimizer must still see
each ``nn.Parameter`` exactly once. Otherwise Adam updates that param twice per step.
"""
from __future__ import annotations

from _fixtures import make_stub_branch, make_stub_query_head
from training.trainer_base import BranchTrainer, TrainerConfig


def test_iter_unique_parameters_dedups_shared_param(tmp_path):
    """Branch and head sharing the same ``nn.Parameter`` instance → yielded once total."""
    branch = make_stub_branch()
    head = make_stub_query_head(name="h")
    branch._param = head._param

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"h": head}},
    )
    params = list(trainer._iter_unique_parameters())
    assert len(params) == 1
    assert params[0] is head._param


def test_iter_unique_parameters_yields_branch_and_head_params_when_distinct(tmp_path):
    """Sanity counterpart: distinct params → both yielded (no over-eager dedup)."""
    branch = make_stub_branch()
    head = make_stub_query_head(name="h")
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"h": head}},
    )
    params = list(trainer._iter_unique_parameters())
    ids = {id(p) for p in params}
    assert id(branch._param) in ids
    assert id(head._param) in ids
    assert len(params) == 2
