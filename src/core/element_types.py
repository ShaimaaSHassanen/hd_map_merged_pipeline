from enum import Enum


class ElementType(str, Enum):
    """Canonical catalog of map element types the pipeline can detect, fuse, score, and export.

    Mirrors the on-disk 3DHD HD_Map/*.json schema. New types must be added here before they can
    flow through the pipeline (heads declare which types they emit; exporters declare which they
    map). String-valued so values are stable across serialization.
    """

    # 2.5D ground elements (BEV branch)
    LANE_MARKING = "lane_marking"
    MARKING_POLYGON = "marking_polygon"
    STOP_LINE = "stop_line"
    ZEBRA_CROSSING = "zebra_crossing"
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
        ElementType.LANE_MARKING,
        ElementType.MARKING_POLYGON,
        ElementType.STOP_LINE,
        ElementType.ZEBRA_CROSSING,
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
