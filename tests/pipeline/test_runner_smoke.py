"""End-to-end pipeline smoke test with stub branches.

Runs `PipelineRunner` over a synthetic dataset that emits one ``Sample`` per index. With
``skip_branch_inference=True`` the runner produces empty exports — the goal is to prove that
fusion → confidence → exporters → review queue all wire together without hitting any
NotImplementedError.
"""
from pathlib import Path

import numpy as np
from torch.utils.data import Dataset

from confidence.router import ConfidenceRouter
from core.confidence import ThresholdConfig
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import OrientedBox3D, Point3D
from data.point_cloud import PointCloud
from data.sample import Sample
from export.lanelet2 import Lanelet2Exporter
from loaders.split_index import SamplePose
from pipeline.runner import PipelineRunner, RunnerConfig


class _StubDataset(Dataset):
    def __init__(self, n: int = 3) -> None:
        self.n = n

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, i: int) -> Sample:
        pose = SamplePose(sample_id=i, run_name="STUB", lat=0, lon=0, alt=0, yaw_deg=0,
                          x_utm=564000.0, y_utm=5934000.0, bev_path=None)
        pc = PointCloud(
            x=np.zeros(0), y=np.zeros(0), z=np.zeros(0),
            intensity=np.zeros(0, dtype=np.float32), is_ground=np.zeros(0, dtype=bool),
            frame="vrf",
        )
        return Sample(
            sample_pose=pose,
            point_cloud=pc,
            voxel_grid=None,
            bev_image=np.zeros((1024, 1024, 3), dtype=np.uint8),
            gt_elements=[
                MapElement(
                    element_type=ElementType.TRAFFIC_SIGN,
                    geometry=OrientedBox3D(center=Point3D(564000.0 + i, 5934000.0, 50.0), width=0.8, height=0.9, depth=0.1),
                    attributes={"cls": "267"},
                    confidence=0.95,
                )
            ],
        )


class _IdentityBranch:
    """Test branch that echoes GT elements with confidence=1.0 — like a perfect detector."""

    name = "identity"

    def forward(self, sample: Sample) -> list[MapElement]:
        return [el.with_confidence(1.0) for el in (sample.gt_elements or [])]


def test_runner_end_to_end(tmp_path: Path):
    dataset = _StubDataset(n=3)
    branches_list = [_IdentityBranch()]
    exporters = [Lanelet2Exporter(source_crs="EPSG:32632")]

    config = RunnerConfig(
        dataset_name="stub",
        branch_names=["identity"],
        exporter_names=["lanelet2"],
        thresholds=ThresholdConfig(default=0.5),
        out_dir=tmp_path,
        skip_branch_inference=False,
    )
    runner = PipelineRunner(dataset=dataset, branches=branches_list, exporters=exporters, config=config)
    results = runner.run()

    assert len(results) == 3
    # Each sample produces one identity-passed element with confidence 1.0 → all to export
    total_export = sum(len(r.export_set) for r in results)
    total_review = sum(len(r.review_set) for r in results)
    assert total_export == 3
    assert total_review == 0

    osm_path = tmp_path / "export" / "lanelet2" / "hd_map.osm"
    assert osm_path.exists()


def test_runner_handles_stub_branches_with_skip(tmp_path: Path):
    """Foundation smoke: skip_branch_inference=True → empty export, no NotImplementedError."""
    from branches.aerial.branch import AerialBranch

    dataset = _StubDataset(n=2)
    branch = AerialBranch(enabled_heads=["traffic_sign"])
    exporters = [Lanelet2Exporter(source_crs="EPSG:32632")]
    config = RunnerConfig(
        dataset_name="stub",
        branch_names=["aerial_3d"],
        exporter_names=["lanelet2"],
        thresholds=ThresholdConfig(default=0.5),
        out_dir=tmp_path,
        skip_branch_inference=True,  # <-- key
    )
    runner = PipelineRunner(dataset=dataset, branches=[branch], exporters=exporters, config=config)
    results = runner.run()
    assert len(results) == 2
    assert sum(len(r.export_set) for r in results) == 0  # nothing detected
    osm = tmp_path / "export" / "lanelet2" / "hd_map.osm"
    assert osm.exists()  # exporter was called and wrote a (possibly empty) OSM document
