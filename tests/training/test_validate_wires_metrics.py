"""Verify ``BranchTrainer.validate()`` returns per-head loss AND per-class / topology metrics.

Pairs a stub feature-extractor branch with a stub :class:`QueryHead` whose
``forward_inference`` echoes ``sample.gt_elements`` verbatim — focuses on the trainer's
metric-aggregation plumbing, not on a real model.
"""
from __future__ import annotations

import numpy as np
from torch.utils.data import DataLoader

from _fixtures import empty_pc, make_stub_branch, make_stub_query_head, pose
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Point3D, Polyline3D
from data.collate import collate_samples
from data.sample import Sample
from training.trainer_base import BranchTrainer, TrainerConfig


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


def _trainer_with_perfect_head(samples, ckpt_dir):
    branch = make_stub_branch()
    head = make_stub_query_head(
        name="stub_head",
        loss_value=0.0,
        predict_gt=True,
        output_element_types=(ElementType.MARKING_LINE, ElementType.RELATION),
    )
    cfg = TrainerConfig(epochs=1, batch_size=1, device="cpu", runs_dir=ckpt_dir)
    return BranchTrainer(
        branch=branch,
        train_dataset=samples,
        val_dataset=samples,
        config=cfg,
        top_level_components={"heads": {"stub_head": head}},
    )


def test_validate_returns_loss_and_metrics(tmp_path):
    """Stub head returns GT verbatim → all metrics are 1.0."""
    samples = [_sample_with_lines() for _ in range(2)]
    loader = DataLoader(samples, batch_size=1, collate_fn=collate_samples)
    trainer = _trainer_with_perfect_head(samples, tmp_path / "ckpt")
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


def test_validate_skips_inference_only_batches(tmp_path):
    """Batches where ``has_gt`` is False contribute no loss and no metrics."""
    inference_only = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=None,
    )
    loader = DataLoader([inference_only], batch_size=1, collate_fn=collate_samples)
    trainer = _trainer_with_perfect_head([inference_only], tmp_path / "ckpt")
    metrics = trainer.validate(loader)
    assert metrics == {}
