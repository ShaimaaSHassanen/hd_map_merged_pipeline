"""Step-based full-val cadence (``val_every_n_steps_full``) + the helper that backs it.

Three behaviors under test:

1. ``val_every_n_steps_full=N`` fires the canonical full-val + best-tracking on
   ``global_step % N == 0``. Scalars land under ``val/<family>/<kind>``, not
   ``val_subset/...``, and ``save_best`` writes a ``.best.pt`` for every component.
2. When the subset and full cadences hit the same step, the subset run is skipped — the
   full pass is a strict superset of it, so re-running the cheaper version is wasted work
   (and would emit duplicate ``val_subset/*`` scalars at the same step).
3. The extracted helper ``_run_full_val_and_track_best`` only triggers ``save_best`` when
   the tracked metric key is present in the returned dict; absent ⇒ metrics returned, no
   ``.best.pt`` write.
"""
from __future__ import annotations

import numpy as np
from torch.utils.data import DataLoader

from _fixtures import empty_pc, make_stub_branch, make_stub_query_head, pose
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.collate import collate_samples
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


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


def _perfect_trainer(samples, ckpt_dir, *, config_overrides: dict | None = None):
    """Mirror ``test_tiered_validation._perfect_trainer`` — perfect-prediction trainer.

    Stub head emits ``sample.gt_elements`` verbatim → ``val_f1/macro == 1.0`` so the
    tracked metric is always present and ``save_best`` always fires on the first call.
    Extra config knobs go through ``config_overrides`` so individual tests don't repeat
    the boilerplate.
    """
    branch = make_stub_branch()
    head = make_stub_query_head(
        name="stub_head",
        loss_value=0.0,
        predict_gt=True,
        output_element_types=(ElementType.MARKING_LINE,),
    )
    base = {"device": "cpu", "runs_dir": ckpt_dir, "mixed_precision": False}
    base.update(config_overrides or {})
    return BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=samples,
        config=TrainerConfig(**base),
        top_level_components={"heads": {"stub_head": head}},
    )


class _Recorder:
    """Capture ``add_scalar`` calls so tests can assert on tag names without parsing tfevents."""

    def __init__(self) -> None:
        self.events: list[tuple[str, float, int]] = []

    def add_scalar(self, tag, value, step):
        self.events.append((tag, float(value), int(step)))

    def flush(self):
        pass

    def close(self):
        pass


def test_val_every_n_steps_full_emits_canonical_val_scalars_on_boundaries(tmp_path):
    """``val_every_n_steps_full=N`` fires full-val on step ``N`` and writes ``val/*`` scalars.

    Run for ``2*N`` steps and confirm the writer received ``val/<family>/<kind>`` tags at
    steps ``N`` and ``2N`` — distinguishing the canonical full-val tags from
    ``val_subset/*``. With ``val_every_n_steps_subset`` unset, *only* full-val should
    appear.
    """
    samples = [_line_sample() for _ in range(4)]
    n = 2  # one batch per step at batch_size=1, so 2 steps = 1 full-val firing
    trainer = _perfect_trainer(
        samples,
        tmp_path / "ckpt",
        config_overrides={
            "epochs": 1,
            "batch_size": 1,
            "max_iters": 2 * n,
            "val_every_n_steps_full": n,
            "val_every_n_steps_subset": None,
            "val_every_n_epochs": 9999,  # sentinel — no epoch-end fire within max_iters
            "log_every_n_steps": 1,
            "track_best_metric": "val_f1/macro",
        },
    )
    recorder = _Recorder()
    trainer._writer = recorder

    trainer.fit()

    val_steps = sorted({step for tag, _, step in recorder.events if tag.startswith("val/")})
    assert val_steps == [n, 2 * n], (
        f"expected full-val firings at steps {[n, 2*n]}, got {val_steps}; "
        f"all val tags: {sorted({t for t,_,_ in recorder.events if t.startswith('val')})}"
    )
    # No subset-prefixed tag should land — subset cadence is None for this test.
    subset_tags = {t for t, _, _ in recorder.events if t.startswith("val_subset/")}
    assert not subset_tags, f"unexpected subset tags emitted: {subset_tags}"


def test_val_every_n_steps_full_writes_best_pt_on_each_firing(tmp_path):
    """Each step-based full-val firing updates ``.best.pt`` for every trainable component.

    With perfect-prediction GT the tracked ``val_f1/macro == 1.0``; the first firing
    writes the best, subsequent firings tie (mode=max → ``save_best`` returns False), so
    the file mtime stays put after the first write but the file must exist by the end of
    the run.
    """
    samples = [_line_sample() for _ in range(4)]
    n = 2
    trainer = _perfect_trainer(
        samples,
        tmp_path,
        config_overrides={
            "epochs": 1,
            "batch_size": 1,
            "max_iters": n,  # exactly one full-val firing
            "val_every_n_steps_full": n,
            "val_every_n_steps_subset": None,
            "val_every_n_epochs": 9999,
            "log_every_n_steps": 1,
            "track_best_metric": "val_f1/macro",
        },
    )
    trainer.fit()

    # Stub branch yields no backbone components (it has no `named_components` content),
    # so the only ``.best.pt`` is the head's. That's the file the test pins. The trainer
    # resolves ``ckpt_dir`` lazily under ``run_dir/checkpoints``; query it on the trainer.
    ckpt_dir = trainer.ckpt_dir
    best_files = list((ckpt_dir / "heads").glob("*.best.pt"))
    assert best_files, (
        f"expected at least one heads/*.best.pt under {ckpt_dir / 'heads'}; "
        f"directory contents: {list((ckpt_dir).rglob('*'))}"
    )


def test_subset_val_skipped_when_full_val_fires_same_step(tmp_path):
    """When subset and full cadences collide on a step, only the full-val runs.

    Identical N for both cadences forces the conflict on every firing step. The skip
    guard means no ``val_subset/*`` tag may appear at any of those steps, while ``val/*``
    must.
    """
    samples = [_line_sample() for _ in range(4)]
    n = 2
    trainer = _perfect_trainer(
        samples,
        tmp_path / "ckpt",
        config_overrides={
            "epochs": 1,
            "batch_size": 1,
            "max_iters": 2 * n,
            "val_every_n_steps_full": n,
            "val_every_n_steps_subset": n,
            "val_every_n_epochs": 9999,
            "val_subset_size": 1,
            "log_every_n_steps": 1,
            "track_best_metric": "val_f1/macro",
        },
    )
    recorder = _Recorder()
    trainer._writer = recorder

    trainer.fit()

    full_steps = {step for tag, _, step in recorder.events if tag.startswith("val/")}
    subset_steps = {step for tag, _, step in recorder.events if tag.startswith("val_subset/")}
    conflict_steps = {n, 2 * n}
    assert conflict_steps.issubset(full_steps), (
        f"full-val should fire on {conflict_steps}; saw {full_steps}"
    )
    assert subset_steps.isdisjoint(conflict_steps), (
        f"subset-val must skip conflict steps {conflict_steps}; saw subset firings at {subset_steps}"
    )


def test_subset_val_still_fires_on_non_conflicting_steps(tmp_path):
    """When subset cadence ≠ full cadence, subset runs on its own boundaries.

    Subset every 2, full every 4: subset must fire at step 2 (no conflict) and full must
    fire at step 4 (where the guard kicks in and subset is suppressed). Confirms the
    guard isn't over-aggressive — it only suppresses on the conflict step.
    """
    samples = [_line_sample() for _ in range(8)]
    trainer = _perfect_trainer(
        samples,
        tmp_path / "ckpt",
        config_overrides={
            "epochs": 1,
            "batch_size": 1,
            "max_iters": 4,
            "val_every_n_steps_subset": 2,
            "val_every_n_steps_full": 4,
            "val_every_n_epochs": 9999,
            "val_subset_size": 1,
            "log_every_n_steps": 1,
            "track_best_metric": "val_f1/macro",
        },
    )
    recorder = _Recorder()
    trainer._writer = recorder

    trainer.fit()

    subset_steps = {step for tag, _, step in recorder.events if tag.startswith("val_subset/")}
    full_steps = {step for tag, _, step in recorder.events if tag.startswith("val/")}
    assert 2 in subset_steps, f"subset should have fired at step 2; saw {subset_steps}"
    assert 4 not in subset_steps, f"subset must skip step 4 (full-val conflict); saw {subset_steps}"
    assert 4 in full_steps, f"full-val should have fired at step 4; saw {full_steps}"


def test_run_full_val_and_track_best_invokes_save_best_when_tracked_metric_present(tmp_path):
    """The helper triggers ``_save_best_components`` when ``track_best_metric`` is in the dict.

    Spy on ``_save_best_components`` to confirm the helper passes the tracked metric value
    through verbatim along with the supplied ``epoch`` / ``step``.
    """
    samples = [_line_sample()]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(
        samples,
        tmp_path / "ckpt",
        config_overrides={"track_best_metric": "val_f1/macro"},
    )

    save_calls: list[dict] = []

    def _spy(*, metric_value, epoch, step):
        save_calls.append({"metric_value": metric_value, "epoch": epoch, "step": step})

    trainer._save_best_components = _spy  # type: ignore[method-assign]

    metrics = trainer._run_full_val_and_track_best(loader, epoch=3, step=42)

    assert metrics, "expected non-empty metrics dict from full-val"
    assert "val_f1/macro" in metrics
    assert len(save_calls) == 1, f"expected one save_best call; got {save_calls}"
    assert save_calls[0]["epoch"] == 3
    assert save_calls[0]["step"] == 42
    assert save_calls[0]["metric_value"] == float(metrics["val_f1/macro"])


def test_run_full_val_and_track_best_skips_save_best_when_metric_missing(tmp_path):
    """When ``track_best_metric`` isn't in the metrics dict, ``save_best`` must NOT fire.

    Configure the trainer to track a non-existent key and confirm:
    - the metrics dict is still returned (the helper's other contract),
    - the spy on ``_save_best_components`` records zero calls.
    """
    samples = [_line_sample()]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(
        samples,
        tmp_path / "ckpt",
        config_overrides={"track_best_metric": "val_does_not_exist/macro"},
    )

    save_calls: list[dict] = []

    def _spy(*, metric_value, epoch, step):  # pragma: no cover - asserted not called
        save_calls.append({"metric_value": metric_value, "epoch": epoch, "step": step})

    trainer._save_best_components = _spy  # type: ignore[method-assign]

    metrics = trainer._run_full_val_and_track_best(loader, epoch=0, step=1)

    assert metrics, "expected non-empty metrics dict even when tracked key is absent"
    assert "val_does_not_exist/macro" not in metrics
    assert save_calls == [], (
        f"save_best must not fire when tracked metric is missing; got calls: {save_calls}"
    )
