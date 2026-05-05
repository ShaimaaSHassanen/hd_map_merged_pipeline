"""UTM-point → tile lookup over HDPC_TileDefinition.json.

The tile-definition file maps each tile name (e.g. "HH_001") to its UTM32N polygon footprint. We
build a shapely STRtree once at construction time so per-pose lookups are O(log N).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from shapely.geometry import Point, Polygon
from shapely.strtree import STRtree


@dataclass(frozen=True)
class TilePolygon:
    name: str
    polygon: Polygon


class TileIndex:
    def __init__(self, tiles: list[TilePolygon]) -> None:
        self._tiles = tiles
        self._tree = STRtree([t.polygon for t in tiles])

    @classmethod
    def from_metadata(cls, metadata_path: Path | str) -> TileIndex:
        path = Path(metadata_path)
        if path.is_dir():
            path = path / "HDPC_TileDefinition.json"
        with path.open("r", encoding="utf-8") as fp:
            raw = json.load(fp)

        tiles: list[TilePolygon] = []
        for entry in raw:
            poly = Polygon(entry["points_utm"])
            tiles.append(TilePolygon(name=entry["name"], polygon=poly))
        return cls(tiles)

    def find_tiles_for_pose(self, x_utm: float, y_utm: float, radius: float = 0.0) -> list[str]:
        """Return tile names whose footprint intersects a circle of the given radius around the pose.

        ``radius=0`` returns only tiles strictly containing the point. A larger radius is needed
        when the crop box around the pose extends beyond a single tile's footprint.
        """
        query = Point(x_utm, y_utm)
        if radius > 0:
            query = query.buffer(radius)

        idxs = self._tree.query(query)
        out = []
        for i in idxs:
            tile = self._tiles[int(i)]
            if tile.polygon.intersects(query):
                out.append(tile.name)
        return out

    def __len__(self) -> int:
        return len(self._tiles)


__all__ = ["TileIndex", "TilePolygon"]
