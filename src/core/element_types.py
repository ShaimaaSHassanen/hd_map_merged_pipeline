from enum import Enum


class ElementType(str, Enum):
    """Canonical catalog of map element shapes the pipeline can detect, fuse, score, and export.

    Mirrors the on-disk 3DHD HD_Map/*.json schema as geometry-shape umbrellas:
    - ``MARKING_LINE`` covers all polylines from ``Markings_Line.json`` (solid lines, dashed
      lines, stop lines, double-solid, …). Sub-class lives in ``MapElement.attributes.kind``.
    - ``MARKING_POLYGON`` covers all polygons from ``Markings_Polygon_*.json`` (arrows,
      zebra crossings, chevrons, text, symbols, negations). Sub-class lives in
      ``MapElement.attributes.kind``.
    - ``CURB`` covers polylines from ``Curbs.json``.
    - ``LANE`` is reserved for lane centerlines emitted by the future deterministic
      ``lane_inference/`` post-processor; no head emits it directly.

    String-valued so values are stable across serialization.
    """

    # 2.5D ground elements (BEV branch)
    MARKING_LINE = "marking_line"
    MARKING_POLYGON = "marking_polygon"
    CURB = "curb"
    LANE = "lane"

    # 3D aerial / vertical elements (point-cloud branch)
    TRAFFIC_SIGN = "traffic_sign"
    TRAFFIC_LIGHT = "traffic_light"
    POLE = "pole"
    CONSTRUCTION_OBSTACLE = "construction_obstacle"
    CONSTRUCTION_SITE = "construction_site"

    # Cross-element relations (sign↔lane, light↔lane, negation, …)
    RELATION = "relation"


GROUND_TYPES = frozenset(
    {
        ElementType.MARKING_LINE,
        ElementType.MARKING_POLYGON,
        ElementType.CURB,
        ElementType.LANE,
    }
)

AERIAL_TYPES = frozenset(
    {
        ElementType.TRAFFIC_SIGN,
        ElementType.TRAFFIC_LIGHT,
        ElementType.POLE,
        ElementType.CONSTRUCTION_OBSTACLE,
        ElementType.CONSTRUCTION_SITE,
    }
)


class RelationType(str, Enum):
    """Sub-class taxonomy for ``ElementType.RELATION`` elements.

    Stored in ``MapElement.attributes["relation_type"]`` so the per-edge confidence router and
    the topology metric can dispatch on it without parsing the umbrella ``ElementType`` value.

    The ``road_topology`` head emits ``SUCCESSOR`` (lane → following lane), ``MERGE``
    (two predecessor lanes → one successor), and ``SPLIT`` (one predecessor → two successors).
    Other relation kinds (sign↔lane, light↔lane) are reserved for future cross-element heads
    and intentionally absent from this enum until they have a concrete producer.
    """

    SUCCESSOR = "successor"
    MERGE = "merge"
    SPLIT = "split"
