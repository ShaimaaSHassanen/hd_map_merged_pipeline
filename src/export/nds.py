"""NDS exporter (Navigation Data Standard) — emits a placeholder bundle directory.

Real NDS is a heavyweight binary format requiring an NDS-Live subscription / proprietary tooling.
This skeleton writes a directory containing a JSON manifest + per-element-type JSON shards so
downstream tooling can convert to actual NDS at integration time. Replace with real binary
encoding once the format mapping is finalized.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from pathlib import Path

from core.element import MapElement
from core.element_types import ElementType
from core.registry import register_exporter
from export.base import ExporterBase
from review.queue import _element_to_jsonable  # reuse the JSON serializer

log = logging.getLogger(__name__)


_ELEMENT_TYPE_TO_NDS_LAYER: dict[ElementType, str] = {
    ElementType.LANE_MARKING: "lane.attributes",
    ElementType.STOP_LINE: "lane.markings",
    ElementType.ZEBRA_CROSSING: "lane.markings",
    ElementType.CURB: "lane.boundaries",
    ElementType.LANE: "road.geometry",
    ElementType.TRAFFIC_SIGN: "road.signs",
    ElementType.TRAFFIC_LIGHT: "road.signs",
    ElementType.POLE: "road.poles",
    ElementType.MARKING_POLYGON: "lane.markings",
    ElementType.CONSTRUCTION_OBSTACLE: "road.obstacles",
    ElementType.CONSTRUCTION_SITE: "road.obstacles",
    ElementType.RELATION: "road.relations",
}


@register_exporter("nds")
class NDSExporter(ExporterBase):
    name = "nds"
    extension = ".nds"  # bundle directory suffix

    def export(self, elements: Iterable[MapElement], out_path: Path) -> Path:
        out_path = Path(out_path)
        if not out_path.suffix:
            out_path = out_path.with_suffix(self.extension)
        out_path.mkdir(parents=True, exist_ok=True)

        sharded: dict[str, list[dict]] = {}
        for el in elements:
            layer = _ELEMENT_TYPE_TO_NDS_LAYER.get(el.element_type)
            if layer is None:
                log.warning("NDSExporter: no layer for ElementType.%s; emitted to 'unmapped'", el.element_type.name)
                layer = "unmapped"
            sharded.setdefault(layer, []).append(_element_to_jsonable(el))

        manifest = {"format": "nds-placeholder", "version": "0.1.0", "layers": sorted(sharded)}
        (out_path / "manifest.json").write_text(json.dumps(manifest, indent=2))
        for layer, rows in sharded.items():
            shard_path = out_path / f"{layer}.json"
            shard_path.write_text(json.dumps(rows, indent=2))
        return out_path


__all__ = ["NDSExporter"]
