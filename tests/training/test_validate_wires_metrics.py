"""Verify ``BranchTrainer.validate()`` returns per-head loss AND per-class / topology metrics.

Stubs the branch with a hand-rolled forward + compute_loss_batch — focuses on the trainer's
metric-aggregation plumbing, not on the actual model.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from _fixtures import empty_pc, pose
from branches.base import Branch
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Point3D, Polyline3D
from data.collate import collate_samples
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


class _StubBranch(Branch):
    """Branch stub: returns a perfect-prediction copy of each sample's GT."""

    name = "stub"

    def __init__(self) -> None:
        super().__init__(enabled_heads=["stub_head"])
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        return torch.zeros(1)

    def forward(self, sample: Sample) -> list[MapElement]:
        # validate() calls branch.forward(sample) directly; override the default head-dispatch
        # impl with a perfect-prediction stub so this file's metric-aggregation tests don't
        # depend on a real backbone or registered heads.
        return list(sample.gt_elements or [])

    def compute_loss(self, sample: Sample):
        return {"stub_head": torch.zeros((), requires_grad=True)}

    def compute_loss_batch(self, samples):
        return {"stub_head": torch.zeros((), requires_grad=True) + self._param.sum() * 0.0}


def _sample_with_lines() -> Sample:
    line_pts = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]], dtype=np.float64)
    edge_attrs = {"relation_type": "successor", "endpoints_utm": [[0.0, 0.0], [10.0, 0.0]]}
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.MARKING_LINE,
                geometry=Polyline3D(points=line_pts),
                attributes={"kind": "solid"},
            ),
            MapElement(
                element_type=ElementType.RELATION,
                geometry=Point3D(x=0.0, y=0.0, z=0.0),
                attributes=edge_attrs,
            ),
        ],
    )


def test_validate_returns_loss_and_metrics():
    """Stub branch returns GT verbatim → all metrics are 1.0."""
    cfg = TrainerConfig(epochs=1, batch_size=1)
    branch = _StubBranch()
    samples = [_sample_with_lines() for _ in range(2)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = BranchTrainer(branch=branch, train_dataset=samples, val_dataset=samples, config=cfg)
    metrics = trainer.validate(loader)

    # Per-head loss key.
    assert "val_loss/stub_head" in metrics

    # Per-class line metrics.
    assert metrics["val_f1/solid"] == 1.0
    assert metrics["val_pr/solid"] == 1.0
    assert metrics["val_re/solid"] == 1.0

    # Topology-edge metrics — namespaced under topology_<relation_type>.
    assert metrics["val_f1/topology_successor"] == 1.0
    assert metrics["val_pr/topology_successor"] == 1.0
    assert metrics["val_re/topology_successor"] == 1.0


def test_validate_skips_inference_only_batches():
    """Batches where ``has_gt`` is False contribute no loss and no metrics."""
    cfg = TrainerConfig(epochs=1, batch_size=1)
    branch = _StubBranch()
    inference_only = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=None,
    )
    loader = DataLoader([inference_only], batch_size=1, collate_fn=collate_samples)
    trainer = BranchTrainer(branch=branch, train_dataset=[inference_only], val_dataset=[inference_only], config=cfg)
    metrics = trainer.validate(loader)
    assert metrics == {}
