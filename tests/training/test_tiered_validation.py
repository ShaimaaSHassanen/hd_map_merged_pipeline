"""``BranchTrainer.validate(subset_size=N)`` and ``_run_validation`` scalar re-tagging.

PR-4 added tiered validation: a cheap subset run every N steps, plus a full run on epoch
boundaries. Subset scalars must land under ``val_subset/*`` so they don't poison the
canonical ``val/*`` series the baseline doc reads.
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


def _perfect_trainer(samples, ckpt_dir):
    """Build a trainer whose stub head emits ``sample.gt_elements`` verbatim → metrics = 1.0."""
    branch = make_stub_branch()
    head = make_stub_query_head(
        name="stub_head",
        loss_value=0.0,
        predict_gt=True,
        output_element_types=(ElementType.MARKING_LINE,),
    )
    return BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=samples,
        config=TrainerConfig(device="cpu", runs_dir=ckpt_dir),
        top_level_components={"heads": {"stub_head": head}},
    )


def test_validate_with_subset_size_caps_samples(tmp_path):
    """``subset_size=2`` reads at most 2 samples even when the loader has more.

    Verified via the per-class GT count: subset run sees ≤ 2 samples, so
    ``val_gt_count/solid`` never exceeds 2.0. The full run sees 5.
    """
    samples = [_line_sample() for _ in range(5)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(samples, tmp_path / "ckpt")
    subset = trainer.validate(loader, subset_size=2)
    full = trainer.validate(loader, subset_size=None)
    assert subset["val_gt_count/solid"] == 2.0
    assert full["val_gt_count/solid"] == 5.0


def test_run_validation_retags_subset_scalars(tmp_path):
    """``_run_validation(scalar_prefix='val_subset')`` writes scalars under ``val_subset/*`` to TB.

    The trainer's writer is captured via a recording stub so we can assert exact tag names
    without depending on a tfevents-file parser.
    """
    samples = [_line_sample() for _ in range(3)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(samples, tmp_path / "ckpt")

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


def test_run_validation_writes_n_prediction_images_to_tb(tmp_path):
    """Pin: ``val_visualize_n_samples=N`` writes exactly N image events tagged
    ``<scalar_prefix>/predictions/<sample_id>`` to TensorBoard.

    Pre-feature there was no way to see what the model actually predicted at val time
    — only scalar F1 / loss numbers. This wires the BEV-overlay renderer into the val
    pass; assert it (a) fires N times, (b) tags them under the right prefix, (c) caps
    at the budget even when the loader has more samples available.
    """
    samples = [_line_sample() for _ in range(5)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(samples, tmp_path / "ckpt")
    trainer.config.val_visualize_n_samples = 3

    images: list[tuple[str, int]] = []

    class _Recorder:
        def add_scalar(self, *args, **kwargs):
            pass

        def add_image(self, tag, img, step):
            images.append((tag, int(step)))

        def flush(self):
            pass

    trainer._writer = _Recorder()
    trainer._run_validation(loader, epoch=0, global_step=42, subset_size=None, scalar_prefix="val")

    assert len(images) == 3, f"expected 3 image events (budget cap), got {len(images)}"
    for tag, step in images:
        assert tag.startswith("val/predictions/"), f"unexpected tag {tag!r}"
        assert step == 42


def test_validate_writes_zero_images_when_budget_zero(tmp_path):
    """Default ``val_visualize_n_samples=0`` skips image rendering entirely.

    Pin: image events are opt-in. Forgetting to set the knob must not silently slow
    down the val pass with cv2 rendering or bloat the event file with image frames.
    """
    samples = [_line_sample() for _ in range(2)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(samples, tmp_path / "ckpt")
    assert trainer.config.val_visualize_n_samples == 0

    images: list = []

    class _Recorder:
        def add_scalar(self, *args, **kwargs):
            pass

        def add_image(self, *args, **kwargs):
            images.append(args)

        def flush(self):
            pass

    trainer._writer = _Recorder()
    trainer._run_validation(loader, epoch=0, global_step=0, subset_size=None, scalar_prefix="val")
    assert images == [], "no image events should fire when val_visualize_n_samples=0"


def test_validate_image_prefix_none_skips_rendering_even_with_budget(tmp_path):
    """When called without ``image_prefix`` (e.g. direct ``validate()`` call from a notebook)
    the image-write path is skipped — the writer is still safe to be None or absent. Pin
    that the budget is gated on the prefix being present, not just on the writer.
    """
    samples = [_line_sample() for _ in range(2)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(samples, tmp_path / "ckpt")
    trainer.config.val_visualize_n_samples = 4

    images: list = []

    class _Recorder:
        def add_scalar(self, *args, **kwargs):
            pass

        def add_image(self, *args, **kwargs):
            images.append(args)

        def flush(self):
            pass

    trainer._writer = _Recorder()
    trainer.validate(loader, subset_size=None)  # no image_prefix
    assert images == [], "validate(image_prefix=None) must not fire image events"


def test_run_validation_returns_canonical_keys_for_best_tracker(tmp_path):
    """``_run_validation`` returns the canonical ``val_*`` keyed dict so the best-tracker
    can read ``val_f1/macro`` regardless of subset / full origin.
    """
    samples = [_line_sample() for _ in range(2)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(samples, tmp_path / "ckpt")
    full_metrics = trainer._run_validation(loader, epoch=0, global_step=0, subset_size=None, scalar_prefix="val")
    subset_metrics = trainer._run_validation(loader, epoch=0, global_step=1, subset_size=1, scalar_prefix="val_subset")
    assert "val_f1/macro" in full_metrics
    assert "val_f1/macro" in subset_metrics  # canonical key, not retagged


def test_run_validation_retag_preserves_family_token(tmp_path, capfd):
    """Retagging ``val_<family>/<kind>`` keys must keep the family token in the TB scalar name.

    Regression for a bug in the retag dict-comp inside ``_run_validation``: the previous
    ``k.split("/", 1)[1]`` form dropped the family token (``loss``/``pr``/``re``/``f1``/
    ``gt_count``), collapsing every per-kind metric into ``<scalar_prefix>/<kind>``. Last-
    wins insertion order then garbled the TB scalars and zeroed the printed
    ``f1_macro`` / ``f1_topology_macro`` summary because the lookups on the next lines
    miss against the broken retag.

    We stub ``validate()`` with a hand-crafted dict (distinct values per key, so
    collisions are visible) and assert the writer received the family-preserving names.
    """
    samples = [_line_sample()]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _perfect_trainer(samples, tmp_path / "ckpt")

    fake_metrics = {
        "val_loss/curbs": 0.11,
        "val_pr/curbs": 0.21,
        "val_re/curbs": 0.31,
        "val_f1/curbs": 0.41,
        "val_pr/solid": 0.22,
        "val_f1/solid": 0.42,
        "val_pr/macro": 0.50,
        "val_re/macro": 0.55,
        "val_f1/macro": 0.60,
        "val_pr/topology_predecessor": 0.71,
        "val_f1/topology_predecessor": 0.72,
        "val_pr/topology_macro": 0.81,
        "val_f1/topology_macro": 0.82,
        "val_gt_count/curbs": 7.0,
        "val_gt_count/solid": 3.0,
    }
    trainer.validate = lambda *a, **kw: dict(fake_metrics)  # type: ignore[method-assign]

    recorded: list[tuple[str, float, int]] = []

    class _Recorder:
        def add_scalar(self, tag, value, step):
            recorded.append((tag, float(value), int(step)))

        def flush(self):
            pass

    trainer._writer = _Recorder()

    returned = trainer._run_validation(
        loader, epoch=0, global_step=42, subset_size=2, scalar_prefix="val_subset"
    )

    tag_to_value = {tag: value for tag, value, _ in recorded}

    expected = {
        "val_subset/loss/curbs": 0.11,
        "val_subset/pr/curbs": 0.21,
        "val_subset/re/curbs": 0.31,
        "val_subset/f1/curbs": 0.41,
        "val_subset/pr/solid": 0.22,
        "val_subset/f1/solid": 0.42,
        "val_subset/pr/macro": 0.50,
        "val_subset/re/macro": 0.55,
        "val_subset/f1/macro": 0.60,
        "val_subset/pr/topology_predecessor": 0.71,
        "val_subset/f1/topology_predecessor": 0.72,
        "val_subset/pr/topology_macro": 0.81,
        "val_subset/f1/topology_macro": 0.82,
        "val_subset/gt_count/curbs": 7.0,
        "val_subset/gt_count/solid": 3.0,
    }
    for tag, value in expected.items():
        assert tag in tag_to_value, f"missing scalar tag: {tag} (got {sorted(tag_to_value)})"
        assert tag_to_value[tag] == value, f"{tag}: expected {value}, got {tag_to_value[tag]}"

    # No two source metrics collided into the same retagged tag.
    assert len(recorded) == len(fake_metrics), (
        f"retag collision: {len(fake_metrics)} input keys → {len(recorded)} writer calls"
    )
    assert len(tag_to_value) == len(fake_metrics)

    # The ``val_subset/<kind>`` shape is what the buggy ``k.split('/', 1)[1]`` produced —
    # any such tag here would mean the family token was dropped.
    bad_shapes = [
        "val_subset/curbs",
        "val_subset/solid",
        "val_subset/macro",
        "val_subset/topology_predecessor",
        "val_subset/topology_macro",
    ]
    for bad in bad_shapes:
        assert bad not in tag_to_value, f"family token dropped: {bad} written instead of val_subset/<family>/{bad.split('/', 1)[1]}"

    # The summary print pulls ``f1_macro`` / ``f1_topology_macro`` from the retagged dict
    # via the post-fix ``val_subset/f1/macro`` lookup. With the bug, both lookups missed
    # and the line printed ``0.0000``.
    err = capfd.readouterr().err
    assert "f1_macro=0.6000" in err, f"expected f1_macro=0.6000 in stderr, got: {err!r}"
    assert "f1_topology_macro=0.8200" in err, f"expected f1_topology_macro=0.8200 in stderr, got: {err!r}"

    # ``loss=...`` line averages tags whose retagged form contains ``/loss/``. Buggy retag
    # produced ``val_subset/curbs`` (no ``/loss/`` substring) → loss averaged over zero
    # keys → printed 0.0000. Post-fix produces ``val_subset/loss/curbs`` → mean = 0.11.
    assert "loss=0.1100" in err, f"expected loss=0.1100 in stderr, got: {err!r}"

    # The returned dict must still be the canonical ``val_*`` keys (best-tracker contract).
    assert returned == fake_metrics
