"""``BranchTrainer._predict_one_sample`` — owning-branch post-stamp.

Heads emit ``MapElement(source=SourceInfo(branch="", ...))`` because they're
modality-agnostic. The dispatch site (the trainer's ``_predict_one_sample`` for
``validate()``, the pipeline runner for inference) is the layer that knows which branch
owns the head and stamps ``branch=branch.name`` via ``stamp_source_branch_if_unset``.

Pre-PR-5 this lived in ``Branch.forward()``'s shim; PR-5 deleted that shim and moved the
post-stamp up the dispatch stack. Pin both branches: the empty-branch case gets stamped,
an explicit non-empty value is preserved (per ``stamp_source_branch_if_unset``'s
fill-empty semantics).
"""
from __future__ import annotations

import numpy as np
import torch

from _fixtures import empty_pc, make_stub_branch, make_stub_query_head, pose
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


def _sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=[],
    )


def _element(*, branch_value: str) -> MapElement:
    return MapElement(
        element_type=ElementType.CURB,
        geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)),
        source=SourceInfo(branch=branch_value, head="h", sample_id="x"),
    )


def test_predict_one_sample_stamps_empty_branch_with_owning_branch_name(tmp_path):
    """A head emitting ``branch=""`` gets the owning branch's ``name`` post-stamped."""
    branch = make_stub_branch(name="ground_2_5d")
    head = make_stub_query_head(name="h")
    head.forward_inference = lambda features_per_branch, sample: [_element(branch_value="")]

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", runs_dir=tmp_path),
        top_level_components={"heads": {"h": head}},
    )
    elements = trainer._predict_one_sample(_sample())
    assert len(elements) == 1
    assert elements[0].source.branch == "ground_2_5d"


def test_predict_one_sample_preserves_explicit_non_empty_branch(tmp_path):
    """Heads that explicitly set ``branch="..."`` (e.g. cross-modal) keep their value."""
    branch = make_stub_branch(name="ground_2_5d")
    head = make_stub_query_head(name="h")
    head.forward_inference = lambda features_per_branch, sample: [_element(branch_value="aerial_3d")]

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", runs_dir=tmp_path),
        top_level_components={"heads": {"h": head}},
    )
    elements = trainer._predict_one_sample(_sample())
    assert len(elements) == 1
    assert elements[0].source.branch == "aerial_3d"


def test_predict_one_sample_skips_branch_forward_when_only_self_contained_heads_enabled(monkeypatch, tmp_path):
    """Pin the validate-time speed lever: when every enabled head has
    ``requires_branch_features=False``, ``_predict_one_sample`` must not call the branch's
    ``forward_features``. The self-contained head is still dispatched and its emitted
    elements still get the post-stamp.

    Mirrors the trainer's loss-time skip path (covered in ``test_query_dispatch.py``) for
    inference-time validation. Without this gate the validation loop incurs a redundant
    backbone forward per sample on the unified-seg-only configuration.
    """
    branch = make_stub_branch(name="ground_2_5d")
    self_contained = make_stub_query_head(name="self_contained", requires_branch_features=False)
    self_contained.forward_inference = lambda features_per_branch, sample: [_element(branch_value="")]

    call_count = {"n": 0}
    real_forward = branch.forward_features

    def _spy(sample):
        call_count["n"] += 1
        return real_forward(sample)

    monkeypatch.setattr(branch, "forward_features", _spy)

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", runs_dir=tmp_path),
        top_level_components={"heads": {"self_contained": self_contained}},
    )
    elements = trainer._predict_one_sample(_sample())

    assert call_count["n"] == 0, "branch.forward_features must not run when no head needs features"
    assert len(elements) == 1, "self-contained head must still be dispatched and emit elements"
    assert elements[0].source.branch == "ground_2_5d"


def test_predict_one_sample_self_contained_head_receives_empty_features_dict(tmp_path):
    """The self-contained head's ``forward_inference`` receives ``features_per_branch={}``
    when no branch ran — pin the contract so head implementations can rely on it.
    """
    branch = make_stub_branch(name="ground_2_5d")
    self_contained = make_stub_query_head(name="self_contained", requires_branch_features=False)
    received: list[dict] = []

    def _capture(features_per_branch, sample):
        received.append(features_per_branch)
        return [_element(branch_value="")]

    self_contained.forward_inference = _capture

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", runs_dir=tmp_path),
        top_level_components={"heads": {"self_contained": self_contained}},
    )
    trainer._predict_one_sample(_sample())

    assert received == [{}], "self-contained head must see an empty features_per_branch dict"


def test_predict_one_sample_runs_branch_when_any_head_requires_features(monkeypatch, tmp_path):
    """Mixed case: one self-contained head + one feature-consuming head → branch runs once."""
    branch = make_stub_branch(name="ground_2_5d")
    self_contained = make_stub_query_head(name="self_contained", requires_branch_features=False)
    self_contained.forward_inference = lambda features_per_branch, sample: []
    feature_consuming = make_stub_query_head(name="needs_feats")
    feature_consuming.forward_inference = lambda features_per_branch, sample: []

    call_count = {"n": 0}
    real_forward = branch.forward_features

    def _spy(sample):
        call_count["n"] += 1
        return real_forward(sample)

    monkeypatch.setattr(branch, "forward_features", _spy)

    trainer = BranchTrainer(
        branch=branch,
        train_dataset=[],
        val_dataset=None,
        config=TrainerConfig(device="cpu", runs_dir=tmp_path),
        top_level_components={
            "heads": {"self_contained": self_contained, "needs_feats": feature_consuming},
        },
    )
    trainer._predict_one_sample(_sample())

    assert call_count["n"] == 1
