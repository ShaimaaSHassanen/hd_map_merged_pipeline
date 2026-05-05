import json
from pathlib import Path

import numpy as np
from PIL import Image

from loaders import bev_image, split_index


def test_load_pre_rendered_png(tmp_path: Path):
    run = "OP_T"
    sample_id = 1
    bev_path = f"HD_BEV/{run}/{sample_id:06d}.png"
    target = tmp_path / bev_path
    target.parent.mkdir(parents=True, exist_ok=True)
    arr = np.random.randint(0, 255, (1024, 1024, 3), dtype=np.uint8)
    Image.fromarray(arr).save(target)

    pose = split_index.SamplePose(
        sample_id=sample_id, run_name=run, lat=0.0, lon=0.0, alt=0.0, yaw_deg=0.0,
        x_utm=0.0, y_utm=0.0, bev_path=bev_path,
    )
    out = bev_image.load(pose, dataset_root=tmp_path)
    assert out.shape == (1024, 1024, 3)
    assert out.dtype == np.uint8
    np.testing.assert_array_equal(out, arr)


def test_missing_png_falls_through_to_error_when_no_pc(tmp_path: Path):
    pose = split_index.SamplePose(
        sample_id=1, run_name="OP_T", lat=0, lon=0, alt=0, yaw_deg=0,
        x_utm=0, y_utm=0, bev_path=None,
    )
    try:
        bev_image.load(pose, dataset_root=tmp_path)
    except FileNotFoundError as e:
        assert "no point cloud supplied" in str(e)
    else:
        raise AssertionError("expected FileNotFoundError")
