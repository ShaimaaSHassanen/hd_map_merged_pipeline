"""Regression: ``scripts/prepare_dataset.py`` accepts the wrapped-under-``dataset:`` YAML
shape and injects a default ``split``.

Pre-fix the script passed the whole YAML to ``dataset_from_config``, which raised
``KeyError: 'name'`` because the dataset config wraps everything under a top-level
``dataset:`` key for ``includes:``-mergeability with ``pipeline.yaml``. The script also
didn't supply a ``split`` (the comment in [configs/datasets/3dhd.yaml](configs/datasets/3dhd.yaml)
explicitly says split is injected at runtime — the trainer / runner do this; the
sanity-check script forgot to). Both bugs are now fixed; this test pins them.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path


_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT_PATH = _REPO_ROOT / "scripts" / "prepare_dataset.py"


def test_prepare_dataset_accepts_wrapped_yaml_with_no_split(tmp_path):
    """Wrapped YAML (top-level ``dataset:`` key, no ``split``) is the canonical shape;
    the script must unwrap it AND inject a default split, then construct the dataset
    without raising.

    Uses a stub dataset registered via PYTHONPATH so the test doesn't need the real
    3DHD data on disk — exercises the script's config-handling, not the dataset adapter.
    """
    stub_pkg = tmp_path / "stubdata"
    stub_pkg.mkdir()
    (stub_pkg / "__init__.py").write_text(
        textwrap.dedent(
            """
            from dataclasses import dataclass
            from pathlib import Path
            import numpy as np

            from core.registry import register_dataset
            from data.point_cloud import PointCloud
            from data.sample import Sample
            from loaders.split_index import SamplePose


            @dataclass
            class _StubCfg:
                root: Path = Path(".")
                split: str = "train"


            @register_dataset("prepare_test_stub")
            class _StubDataset:
                def __init__(self, config: _StubCfg) -> None:
                    self.config = config
                    self._poses = [
                        SamplePose(
                            sample_id=i, run_name="STUB", lat=0, lon=0, alt=0,
                            yaw_deg=0, x_utm=0, y_utm=0, bev_path=None,
                        )
                        for i in range(3)
                    ]

                def __len__(self):
                    return len(self._poses)

                def __getitem__(self, i):
                    return Sample(
                        sample_pose=self._poses[i],
                        point_cloud=PointCloud(
                            x=np.zeros(0), y=np.zeros(0), z=np.zeros(0),
                            intensity=np.zeros(0, dtype=np.float32),
                            is_ground=np.zeros(0, dtype=bool), frame="vrf",
                        ),
                        voxel_grid=None,
                        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
                        gt_elements=None,
                    )
            """
        ),
        encoding="utf-8",
    )
    config_path = tmp_path / "stub_dataset.yaml"
    config_path.write_text(
        "dataset:\n  name: prepare_test_stub\n  root: .\n",
        encoding="utf-8",
    )

    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join([
            str(tmp_path),
            str(_REPO_ROOT / "src"),
            os.environ.get("PYTHONPATH", ""),
        ]).rstrip(os.pathsep),
    }
    runner = textwrap.dedent(
        f"""
        import sys
        sys.path.insert(0, {str(_SCRIPT_PATH.parent)!r})
        import _bootstrap  # noqa: F401
        import stubdata  # noqa: F401  (registers the stub dataset)
        sys.argv = [
            'prepare_dataset.py',
            '--config', {str(config_path)!r},
            '--limit', '2',
        ]
        import runpy
        runpy.run_path({str(_SCRIPT_PATH)!r}, run_name='__main__')
        """
    )
    proc = subprocess.run(
        [sys.executable, "-c", runner], cwd=_REPO_ROOT, env=env, capture_output=True, text=True,
    )
    assert proc.returncode == 0, f"prepare_dataset failed:\nstdout={proc.stdout}\nstderr={proc.stderr}"
    assert "Dataset: prepare_test_stub" in proc.stdout
    assert "split=train" in proc.stdout
    # Two samples printed (limit=2 and dataset has 3 → loops twice).
    assert proc.stdout.count("[0] key=") == 1
    assert proc.stdout.count("[1] key=") == 1
