# """``BranchTrainer`` TensorBoard wiring — ``_build_writer`` + per-step / per-epoch scalars.

# When ``tensorboard_dir`` is set, ``fit()`` should create a timestamped subdir under it and
# write at least one event file. We don't parse the file — its existence is enough to verify
# the writer was constructed and flushed.
# """
# from __future__ import annotations

# import numpy as np
# import pytest
# import torch
# from torch import nn

# from _fixtures import empty_pc, pose
# from branches.base import Branch
# from core.element import MapElement
# from data.sample import Sample
# from training.trainer_base import BranchTrainer, TrainerConfig


# pytest.importorskip("torch.utils.tensorboard")


# class _StubBranch(Branch):
#     name = "stub"

#     def __init__(self) -> None:
#         super().__init__(enabled_heads=["stub_head"])
#         self._param = nn.Parameter(torch.zeros(1))

#     def forward(self, sample: Sample) -> list[MapElement]:
#         return list(sample.gt_elements or [])

#     def compute_loss(self, sample: Sample):
#         return {"stub_head": torch.zeros((), requires_grad=True)}

#     def compute_loss_batch(self, samples):
#         return {"stub_head": torch.zeros((), requires_grad=True) + self._param.sum() * 0.0}


# def _bare_sample() -> Sample:
#     return Sample(
#         sample_pose=pose(),
#         point_cloud=empty_pc(),
#         voxel_grid=None,
#         bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
#         gt_elements=[],
#     )


# def test_writer_is_none_without_tensorboard_dir_and_writes_event_file_with_one(tmp_path):
#     """``tensorboard_dir=None`` → no writer. Setting it makes ``fit()`` write an event file.

#     Two paths in one test: the negative branch is a one-line invariant; the positive branch
#     runs ``fit()`` for one step and asserts a tfevents file lands in a timestamped subdir.
#     """
#     branch_no_tb = _StubBranch()
#     no_tb_trainer = BranchTrainer(
#         branch=branch_no_tb,
#         train_dataset=[],
#         val_dataset=None,
#         config=TrainerConfig(device="cpu", tensorboard_dir=None, ckpt_dir=tmp_path / "ckpt0"),
#     )
#     assert no_tb_trainer._writer is None

#     branch = _StubBranch()
#     samples = [_bare_sample()]
#     cfg = TrainerConfig(
#         epochs=1,
#         batch_size=1,
#         max_iters=2,
#         device="cpu",
#         tensorboard_dir=tmp_path / "tb",
#         ckpt_dir=tmp_path / "ckpt",
#         log_every_n_steps=1,
#         mixed_precision=False,
#     )
#     trainer = BranchTrainer(
#         branch=branch, train_dataset=samples, val_dataset=None, config=cfg
#     )
#     assert trainer._writer is not None
#     trainer.fit()

#     tb_root = tmp_path / "tb"
#     subdirs = [p for p in tb_root.iterdir() if p.is_dir()]
#     assert len(subdirs) == 1, f"expected one timestamped subdir, got {subdirs}"
#     events = list(subdirs[0].glob("events.out.tfevents.*"))
#     assert events, f"no tfevents file in {subdirs[0]}"
