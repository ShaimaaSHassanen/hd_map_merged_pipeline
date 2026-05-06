"""``Branch.requires`` validation — trainer hard-fails when declared fields are missing."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import Branch
from branches.ground.branch import GroundBranch
from branches.aerial.branch import AerialBranch
from core.element import MapElement
from data.point_cloud import PointCloud
from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX
from training.trainer_base import (
    BranchTrainer,
    TrainerConfig,
    apply_requires_to_dataset_configs,
    dataset_flags_from_requires,
)


def _populated_bev_sample() -> Sample:
    """``Sample`` with a populated BEV (non-zero pixels) and an empty point cloud."""
    bev = np.random.default_rng(0).integers(0, 255, size=(BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=bev,
        gt_elements=[],
    )


def _empty_bev_sample() -> Sample:
    """``Sample`` with the zero-fallback BEV (what the dataset emits when ``enable_bev=False``)."""
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8),
        gt_elements=[],
    )


class _ListDataset:
    """Minimal in-memory dataset stand-in used by these unit tests."""

    def __init__(self, samples: list[Sample]) -> None:
        self._samples = samples

    def __len__(self) -> int:
        return len(self._samples)

    def __getitem__(self, idx: int) -> Sample:
        return self._samples[idx]


def test_branch_requires_default_is_empty():
    """``Branch.requires`` defaults to an empty list — branches must opt in explicitly."""
    assert Branch.requires == []


def test_ground_branch_declares_bev_image():
    assert GroundBranch.requires == ["bev_image"]


def test_aerial_branch_declares_voxel_grid():
    assert AerialBranch.requires == ["voxel_grid"]


def test_dataset_flags_from_requires_bev():
    assert dataset_flags_from_requires(["bev_image"]) == {"enable_bev": True}


def test_dataset_flags_from_requires_voxel():
    """Voxel grid implies enabling both voxelization and the underlying point cloud."""
    flags = dataset_flags_from_requires(["voxel_grid"])
    assert flags == {"enable_voxelization": True, "enable_point_cloud": True}


def test_dataset_flags_from_requires_unknown():
    with pytest.raises(ValueError, match="unknown Branch.requires field"):
        dataset_flags_from_requires(["unknown_field"])


def test_sample_has_field_bev_real_data():
    assert _populated_bev_sample().has_field("bev_image") is True


def test_sample_has_field_bev_empty_fallback():
    assert _empty_bev_sample().has_field("bev_image") is False


def test_sample_has_field_voxel_grid_none():
    assert _populated_bev_sample().has_field("voxel_grid") is False


def test_sample_has_field_unknown_raises():
    with pytest.raises(ValueError, match="unknown field name"):
        _populated_bev_sample().has_field("nonsense")


class _MockBranch(Branch):
    """Test branch that declares custom requires; never exercises the heavy backbone."""

    name = "mock"

    def __init__(self, requires: list[str]) -> None:
        super().__init__(enabled_heads=[])
        # Override the class attribute on this instance so each test can pick its requires.
        self.requires = list(requires)

    def forward(self, sample):  # pragma: no cover — never called
        return []

    def compute_loss(self, sample):  # pragma: no cover — never called
        return {}


def _trainer_with(branch: _MockBranch, dataset: _ListDataset) -> BranchTrainer:
    return BranchTrainer(
        branch=branch,
        train_dataset=dataset,  # type: ignore[arg-type]
        val_dataset=None,
        config=TrainerConfig(device="cpu", mixed_precision=False, ckpt_dir=Path("/tmp/_unused")),
    )


def test_validate_passes_when_required_fields_present():
    """Happy path: branch needs ``bev_image``, dataset emits a populated BEV."""
    branch = _MockBranch(requires=["bev_image"])
    trainer = _trainer_with(branch, _ListDataset([_populated_bev_sample()]))
    trainer._validate_sample_against_requires()  # must not raise


def test_validate_raises_when_required_field_empty():
    """Error path: branch needs ``bev_image`` but dataset emits a zero BEV → hard-fail."""
    branch = _MockBranch(requires=["bev_image"])
    trainer = _trainer_with(branch, _ListDataset([_empty_bev_sample()]))
    with pytest.raises(ValueError, match="requires \\['bev_image'\\]"):
        trainer._validate_sample_against_requires()


def test_validate_noop_when_branch_declares_no_requires():
    """Branches without a ``requires`` declaration skip the check entirely."""
    branch = _MockBranch(requires=[])
    trainer = _trainer_with(branch, _ListDataset([_empty_bev_sample()]))
    trainer._validate_sample_against_requires()  # must not raise


def test_dataset_flags_from_requires_point_cloud():
    """A branch declaring ``point_cloud`` enables only the point-cloud flag (no voxelization)."""
    assert dataset_flags_from_requires(["point_cloud"]) == {"enable_point_cloud": True}


def _populated_pc_sample() -> Sample:
    """``Sample`` with a non-empty ``PointCloud`` (3 points) — for ``has_field('point_cloud')``."""
    pc = PointCloud(
        x=np.array([0.0, 1.0, 2.0]),
        y=np.array([0.0, 1.0, 2.0]),
        z=np.array([0.0, 0.0, 0.0]),
        intensity=np.zeros(3, dtype=np.float32),
        is_ground=np.zeros(3, dtype=bool),
        frame="vrf",
    )
    return Sample(
        sample_pose=pose(),
        point_cloud=pc,
        voxel_grid=None,
        bev_image=np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8),
        gt_elements=None,
    )


def test_sample_has_field_point_cloud_populated():
    assert _populated_pc_sample().has_field("point_cloud") is True


def test_sample_has_field_point_cloud_empty():
    """``empty_pc()`` (length-0) is the dataset's fallback when ``enable_point_cloud=False``."""
    assert _populated_bev_sample().has_field("point_cloud") is False


def test_sample_has_field_gt_elements_populated_and_none():
    """``gt_elements`` is ``None`` in inference mode; an empty list is still "populated" (training)."""
    inference = _populated_bev_sample()
    inference.gt_elements = None
    assert inference.has_field("gt_elements") is False
    training = _populated_bev_sample()
    # Empty-list training sample (e.g. a frame with no GT detections) still counts as populated.
    training.gt_elements = []
    assert training.has_field("gt_elements") is True


def test_sample_has_field_sample_pose_populated():
    """``sample_pose`` is always populated by ``BaseDataset._build_sample``."""
    assert _populated_bev_sample().has_field("sample_pose") is True


def test_validate_lists_all_missing_fields_in_error():
    """Multi-field ``requires`` enumerates every missing field in the error message."""
    branch = _MockBranch(requires=["bev_image", "voxel_grid"])
    trainer = _trainer_with(branch, _ListDataset([_empty_bev_sample()]))
    with pytest.raises(ValueError) as excinfo:
        trainer._validate_sample_against_requires()
    msg = str(excinfo.value)
    assert "bev_image" in msg
    assert "voxel_grid" in msg


class _StubBranch(Branch):
    """No-op branch for ``fit()``-level integration tests; one trivial trainable head."""

    name = "stub"

    def __init__(self, requires: list[str]) -> None:
        super().__init__(enabled_heads=["stub_head"])
        self.heads["stub_head"] = nn.Linear(1, 1)
        self.requires = list(requires)

    def forward(self, sample: Sample) -> list[MapElement]:
        return list(sample.gt_elements or [])

    def compute_loss(self, sample: Sample):
        return {"stub_head": (self.heads["stub_head"].weight ** 2).sum()}

    def compute_loss_batch(self, samples):
        return {"stub_head": (self.heads["stub_head"].weight ** 2).sum()}


def test_fit_invokes_validation_and_aborts_before_first_batch(tmp_path):
    """``fit()`` calls ``_validate_sample_against_requires`` first — empty data → no checkpoint.

    Guards against regressions where someone removes the call site or moves it past the
    first optimizer step. Verified by absence of the saved checkpoint that ``fit()`` would
    otherwise write at ``max_iters=1``.
    """
    branch = _StubBranch(requires=["bev_image"])
    cfg = TrainerConfig(
        epochs=1,
        batch_size=1,
        max_iters=1,
        device="cpu",
        mixed_precision=False,
        ckpt_dir=tmp_path / "ckpt",
        log_every_n_steps=1,
    )
    trainer = BranchTrainer(
        branch=branch,
        train_dataset=_ListDataset([_empty_bev_sample()]),  # type: ignore[arg-type]
        val_dataset=None,
        config=cfg,
    )
    with pytest.raises(ValueError, match=r"requires \['bev_image'\]"):
        trainer.fit()
    assert not (tmp_path / "ckpt" / "stub" / "stub_head.pt").exists()


def test_apply_requires_to_dataset_configs_overrides_yaml_flags():
    """``apply_requires_to_dataset_configs`` overrides YAML ``enable_*`` from ``branch.requires``.

    Mimics a YAML that left BEV disabled by mistake (typical copy-paste from an aerial config);
    a ground branch declaring ``requires=["bev_image"]`` must flip it back on for both splits.
    """
    raw = {
        "dataset": {"name": "three_dhd", "enable_bev": False},
        "val_dataset": {"name": "three_dhd", "enable_bev": False},
    }
    apply_requires_to_dataset_configs(raw, _MockBranch(requires=["bev_image"]))
    assert raw["dataset"]["enable_bev"] is True
    assert raw["val_dataset"]["enable_bev"] is True


def test_apply_requires_to_dataset_configs_skips_missing_val_dataset():
    """A YAML without ``val_dataset`` (eval-only branches) must not crash the helper."""
    raw = {"dataset": {"name": "three_dhd"}}
    apply_requires_to_dataset_configs(raw, _MockBranch(requires=["voxel_grid"]))
    assert raw["dataset"]["enable_voxelization"] is True
    assert raw["dataset"]["enable_point_cloud"] is True
    assert "val_dataset" not in raw
