import json
from pathlib import Path

from loaders.tile_index import TileIndex


def test_find_tiles_for_pose(tmp_path: Path):
    metadata = [
        {"name": "HH_001", "points_utm": [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]},
        {"name": "HH_002", "points_utm": [[10, 0], [20, 0], [20, 10], [10, 10], [10, 0]]},
    ]
    meta_path = tmp_path / "HDPC_TileDefinition.json"
    meta_path.write_text(json.dumps(metadata))

    idx = TileIndex.from_metadata(tmp_path)
    assert idx.find_tiles_for_pose(5.0, 5.0) == ["HH_001"]
    assert idx.find_tiles_for_pose(15.0, 5.0) == ["HH_002"]

    # Pose on the boundary with a small radius hits both
    overlap = sorted(idx.find_tiles_for_pose(10.0, 5.0, radius=0.5))
    assert overlap == ["HH_001", "HH_002"]
