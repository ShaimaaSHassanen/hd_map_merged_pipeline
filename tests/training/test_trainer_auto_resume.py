"""``BranchTrainer`` auto-resume — second trainer in the same phase loads prior weights.

End-to-end pin of the per-run layout: trainer #1 trains, saves ``heads/stub_head.pt`` under
``<runs_dir>/<phase>/<run1>/checkpoints/``; trainer #2 (same ``runs_dir`` + ``phase``,
``resume_from='latest'``) resolves to trainer #1's run dir AND actually loads its weights
into the corresponding component.

A fresh-init head's parameter is the all-zeros sentinel; trainer #1 saturates it to a known
non-zero value, saves, and trainer #2 (built fresh) must observe that exact non-zero value
on its head's parameter after ``fit()``'s ``_load_all_components`` runs.
"""
from __future__ import annotations

import time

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


def _build_trainer(tmp_path, *, phase: str, run_name: str | None, resume_from: str, head):
    samples = [_bare_sample() for _ in range(4)]
    cfg = TrainerConfig(
        epochs=1,
        batch_size=1,
        max_iters=1,
        device="cpu",
        mixed_precision=False,
        runs_dir=tmp_path,
        phase=phase,
        run_name=run_name,
        resume_from=resume_from,
        log_every_n_steps=100,
    )
    return BranchTrainer(
        branch=make_stub_branch(),
        train_dataset=samples,
        val_dataset=None,
        config=cfg,
        top_level_components={"heads": {"stub_head": head}},
    )


def test_resume_latest_loads_prior_runs_weights_into_new_trainer(tmp_path):
    """Trainer #2 must load trainer #1's checkpoint and end up with the saturated parameter.

    The stub head's ``_param`` starts at zero. Trainer #1 sets it to a sentinel value before
    ``fit()`` so the saved ``.pt`` carries that value. Trainer #2 — built freshly with its
    own zero-initialized head — must end up with the same sentinel after ``fit()`` runs the
    cold-start load from the resolved resume dir.
    """
    sentinel = 0.4242

    head1 = make_stub_query_head(name="stub_head", loss_value=1.0)
    with torch.no_grad():
        head1._param.fill_(sentinel)
    trainer1 = _build_trainer(
        tmp_path, phase="phase_x", run_name="run01", resume_from="none", head=head1,
    )
    # Trainer #1 must not see itself as the resume target.
    assert trainer1.resume_from_dir is None
    trainer1.fit()
    saved_pt = trainer1.ckpt_dir / "heads" / "stub_head.pt"
    assert saved_pt.exists(), "trainer #1 must have written its head checkpoint"

    # Sleep a hair so trainer #2's run dir has a strictly newer mtime than trainer #1 — but
    # auto-resume excludes trainer #2's own dir, so this is belt-and-suspenders.
    time.sleep(0.05)

    head2 = make_stub_query_head(name="stub_head", loss_value=1.0)
    # Verify the freshly-built head starts at zero — proves the post-load sentinel is real.
    assert torch.all(head2._param == 0)
    trainer2 = _build_trainer(
        tmp_path, phase="phase_x", run_name="run02", resume_from="latest", head=head2,
    )

    # Resume resolution must point at trainer #1's run dir, not trainer #2's own.
    assert trainer2.resume_from_dir is not None
    assert trainer2.resume_from_dir.resolve() == trainer1.run_dir.resolve()
    assert trainer2.run_dir.resolve() != trainer1.run_dir.resolve()

    trainer2.fit()

    # Post-fit, trainer #2's head must hold trainer #1's saved sentinel — proof the load
    # path actually flowed weights from disk into the component.
    assert torch.allclose(head2._param.detach(), torch.tensor([sentinel])), (
        f"trainer #2's head parameter must equal trainer #1's saved sentinel ({sentinel}); "
        f"got {head2._param.detach().tolist()}"
    )
