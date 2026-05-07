"""``BranchTrainer._set_train_mode`` — toggles branch + every top-level component.

Pre-PR-5 the trainer called ``branch.train()`` / ``branch.eval()`` directly. After PR-3c
heads / fusion / decoders moved out of ``branch.heads``, so their dropout / batchnorm
layers stayed in train mode during validation (and vice-versa). PR-5 introduced this
helper; pin both directions so a regression that drops the top-level loop gets caught.
"""
from __future__ import annotations

from _fixtures import make_stub_branch, make_stub_query_head
from training.trainer_base import BranchTrainer, TrainerConfig


def _trainer(tmp_path):
    branch = make_stub_branch()
    head = make_stub_query_head(name="h")
    return BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", ckpt_dir=tmp_path / "ckpt"),
        top_level_components={"heads": {"h": head}},
    ), branch, head


def test_set_train_mode_false_sets_branch_and_head_to_eval(tmp_path):
    """``False`` puts every component in eval mode — branch + every top-level head."""
    trainer, branch, head = _trainer(tmp_path)
    trainer._set_train_mode(False)
    assert branch.training is False
    assert head.training is False


def test_set_train_mode_true_sets_branch_and_head_to_train(tmp_path):
    """``True`` re-enables train mode on the same set after a prior eval flip."""
    trainer, branch, head = _trainer(tmp_path)
    trainer._set_train_mode(False)
    trainer._set_train_mode(True)
    assert branch.training is True
    assert head.training is True
