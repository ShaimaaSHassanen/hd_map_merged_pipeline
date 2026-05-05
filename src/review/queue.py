"""On-disk JSONL review queue for low-confidence elements."""
from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator

import numpy as np

from core.element import MapElement
from core.element_types import ElementType
from core.geometry import OrientedBox3D, Point3D, Polygon3D, Polyline3D


class ReviewQueue:
    """Append-only JSONL queue. Each line is one ``MapElement`` serialized to JSON.

    Reviewers consume lines, edit attributes / geometry / element_type as needed, and write back
    a ``reviewed.jsonl`` file (same schema, with ``confidence=1.0`` and a ``reviewer`` field
    in ``meta``). The ``feedback.ingest_reviewed`` function processes that.
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, elements: Iterable[MapElement]) -> int:
        n = 0
        with self.path.open("a", encoding="utf-8") as fp:
            for el in elements:
                fp.write(json.dumps(_element_to_jsonable(el), ensure_ascii=False) + "\n")
                n += 1
        return n

    def __iter__(self) -> Iterator[MapElement]:
        if not self.path.exists():
            return iter([])
        with self.path.open("r", encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                yield _jsonable_to_element(json.loads(line))


def _element_to_jsonable(el: MapElement) -> dict[str, Any]:
    geom = el.geometry
    if isinstance(geom, Point3D):
        geom_payload = {"kind": "point", "x": geom.x, "y": geom.y, "z": geom.z, "frame": geom.frame}
    elif isinstance(geom, OrientedBox3D):
        geom_payload = {
            "kind": "oriented_box",
            "center": {"x": geom.center.x, "y": geom.center.y, "z": geom.center.z, "frame": geom.center.frame},
            "width": geom.width,
            "height": geom.height,
            "depth": geom.depth,
            "yaw": geom.yaw,
        }
    elif isinstance(geom, Polyline3D):
        geom_payload = {"kind": "polyline", "points": geom.points.tolist(), "frame": geom.frame}
    elif isinstance(geom, Polygon3D):
        geom_payload = {"kind": "polygon", "points": geom.points.tolist(), "frame": geom.frame}
    else:
        raise TypeError(f"Unsupported geometry type for serialization: {type(geom).__name__}")

    return {
        "element_id": el.element_id,
        "element_type": el.element_type.value,
        "geometry": geom_payload,
        "attributes": el.attributes,
        "confidence": el.confidence,
        "descriptor": el.descriptor.tolist() if el.descriptor is not None else None,
        "source": asdict(el.source) if el.source is not None and is_dataclass(el.source) else None,
    }


def _jsonable_to_element(payload: dict[str, Any]) -> MapElement:
    geom_payload = payload["geometry"]
    kind = geom_payload["kind"]
    if kind == "point":
        geom = Point3D(x=geom_payload["x"], y=geom_payload["y"], z=geom_payload["z"], frame=geom_payload.get("frame", "utm"))
    elif kind == "oriented_box":
        c = geom_payload["center"]
        geom = OrientedBox3D(
            center=Point3D(x=c["x"], y=c["y"], z=c["z"], frame=c.get("frame", "utm")),
            width=geom_payload["width"],
            height=geom_payload["height"],
            depth=geom_payload["depth"],
            yaw=geom_payload["yaw"],
        )
    elif kind == "polyline":
        geom = Polyline3D(points=np.asarray(geom_payload["points"], dtype=np.float64), frame=geom_payload.get("frame", "utm"))
    elif kind == "polygon":
        geom = Polygon3D(points=np.asarray(geom_payload["points"], dtype=np.float64), frame=geom_payload.get("frame", "utm"))
    else:
        raise ValueError(f"Unknown geometry kind: {kind}")

    descriptor = payload.get("descriptor")
    src_payload = payload.get("source")
    source = None
    if src_payload is not None:
        from core.element import SourceInfo

        source = SourceInfo(**src_payload)

    return MapElement(
        element_type=ElementType(payload["element_type"]),
        geometry=geom,
        attributes=payload.get("attributes", {}),
        confidence=float(payload.get("confidence", 0.0)),
        descriptor=np.asarray(descriptor, dtype=np.float32) if descriptor is not None else None,
        source=source,
        element_id=payload.get("element_id") or "",
    )


__all__ = ["ReviewQueue"]
