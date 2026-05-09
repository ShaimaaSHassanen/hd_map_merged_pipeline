"""``BranchTrainer`` TensorBoard wiring — writer always lives under ``run_dir/tb/``.

Every training launch produces TB events under ``<runs_dir>/<phase>/<run_name>/tb/``.
``fit()`` writes at least one event file there. We don't parse the file — its existence
is enough to verify the writer was constructed and flushed.
"""

from __future__ import annotations

import numpy as np
import pytest

from _fixtures import empty_pc, make_stub_branch, make_stub_query_head, pose
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig

pytest.importorskip("torch.utils.tensorboard")


def _bare_sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=[],
    )


def test_writer_lives_under_run_dir_and_writes_event_file(tmp_path):
    """``BranchTrainer`` always builds a SummaryWriter under ``run_dir / "tb"`` and
    ``fit()`` flushes at least one tfevents file there.
    """
    samples = [_bare_sample()]
    cfg = TrainerConfig(
        epochs=1, batch_size=1, max_iters=2, device="cpu",
        runs_dir=tmp_path, log_every_n_steps=1, mixed_precision=False,
    )
    trainer = BranchTrainer(
        branch=make_stub_branch(),
        train_dataset=samples,
        val_dataset=None,
        config=cfg,
        top_level_components={"heads": {"stub_head": make_stub_query_head(name="stub_head", loss_value=1.0)}},
    )
    assert trainer._writer is not None
    assert trainer.tb_dir == trainer.run_dir / "tb"
    trainer.fit()

    events = list(trainer.tb_dir.glob("events.out.tfevents.*"))
    assert events, f"no tfevents file in {trainer.tb_dir}"
