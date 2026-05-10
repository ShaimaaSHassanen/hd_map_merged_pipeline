"""Road-topology head — lane centerline detection + relation edge derivation.

The head holds learnable lane-query tokens that cross-attend to ground features and
decode to (presence, polyline_control_points) — the lane centerline geometry. Topology
relations between lanes (successor / merge / split) are **derived post-decode** from
endpoint proximity and heading alignment, then emitted as additional :class:`MapElement`
records with ``element_type=RELATION``.

This is the acknowledged-weak baseline the README calls out — BEV alone can't reliably
recover lane topology. The head emits both ``LANE`` and ``RELATION`` elements per
inference call so downstream consumers (fusion, exporters) see the full topology graph;
topology F1 is expected to stay low until Phase 3's OSM + trajectory BEV channels give
the model the road-network priors it currently lacks.
"""
from __future__ import annotations

import numpy as np
import torch

from core.element import MapElement, SourceInfo
from core.element_types import ElementType, RelationType
from core.geometry import Polyline3D
from core.registry import register_head
from data.sample import Sample
from heads._bev_bases import BEVPolylineQueryHead


@register_head("head:road_topology")
class RoadTopologyHead(BEVPolylineQueryHead):
    """Lane-query head with post-decode endpoint-pairing for topology relations."""

    name = "road_topology"
    output_element_types = (ElementType.LANE, ElementType.RELATION)
    element_type = ElementType.LANE
    presence_threshold = 0.5

    def __init__(
        self,
        *,
        decoder,
        in_channels: int = 256,
        num_queries: int = 50,
        num_attn_heads: int = 4,
        attn_dropout: float = 0.0,
        num_decoder_layers: int = 3,
        ffn_hidden: int | None = None,
        presence_threshold: float | None = None,
        dn=None,
        endpoint_proximity_m: float = 5.0,
        heading_alignment_cos_min: float = 0.5,
    ) -> None:
        super().__init__(
            decoder=decoder,
            in_channels=in_channels,
            num_queries=num_queries,
            num_attn_heads=num_attn_heads,
            attn_dropout=attn_dropout,
            num_decoder_layers=num_decoder_layers,
            ffn_hidden=ffn_hidden,
            presence_threshold=presence_threshold,
            dn=dn,
        )
        self.endpoint_proximity_m = float(endpoint_proximity_m)
        self.heading_alignment_cos_min = float(heading_alignment_cos_min)

    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        lane_elements = super().forward_inference(features_per_branch, sample)
        if len(lane_elements) < 2:
            return lane_elements
        relation_elements = _pair_endpoints(
            lane_elements,
            proximity_m=self.endpoint_proximity_m,
            cos_min=self.heading_alignment_cos_min,
            source=SourceInfo(branch="", head=self.name, sample_id=sample.key),
        )
        return lane_elements + relation_elements


def _pair_endpoints(
    candidates: list[MapElement],
    *,
    proximity_m: float,
    cos_min: float,
    source: SourceInfo,
) -> list[MapElement]:
    """Connect adjacent lane-centerline endpoints into ``RELATION`` edges.

    For each ordered pair of distinct candidate lanes (``a``, ``b``), check the unique
    forward-direction endpoint pair (``a``'s last point → ``b``'s first point). A pair is
    connected when:

    1. The endpoints are within ``proximity_m`` Euclidean distance, AND
    2. The unit heading vectors at the two endpoints align (cosine ≥ ``cos_min``) — i.e.
       lane ``a`` flows into lane ``b`` rather than meeting head-on.

    Resulting edges are tagged ``successor``; if multiple edges originate from the same
    predecessor lane they're upgraded to ``split``, and if multiple converge on the same
    successor lane they're upgraded to ``merge``. The relation's ``confidence`` decays
    linearly with distance: ``1 - dist / proximity_m``.
    """
    raw: list[dict] = []
    for i, a in enumerate(candidates):
        if not isinstance(a.geometry, Polyline3D) or a.geometry.points.shape[0] < 2:
            continue
        a_end = a.geometry.points[-1, :2]
        a_heading = _normalize2(a.geometry.points[-1, :2] - a.geometry.points[-2, :2])
        for j, b in enumerate(candidates):
            if i == j:
                continue
            if not isinstance(b.geometry, Polyline3D) or b.geometry.points.shape[0] < 2:
                continue
            b_start = b.geometry.points[0, :2]
            b_heading = _normalize2(b.geometry.points[1, :2] - b.geometry.points[0, :2])
            dist = float(np.linalg.norm(a_end - b_start))
            if dist > proximity_m:
                continue
            cos_align = float(a_heading @ b_heading)
            if cos_align < cos_min:
                continue
            raw.append({"i": i, "j": j, "p_a": a_end, "p_b": b_start, "dist": dist})

    out_counts: dict[int, int] = {}
    in_counts: dict[int, int] = {}
    for e in raw:
        out_counts[e["i"]] = out_counts.get(e["i"], 0) + 1
        in_counts[e["j"]] = in_counts.get(e["j"], 0) + 1

    edges: list[MapElement] = []
    for e in raw:
        if out_counts.get(e["i"], 0) > 1:
            rel_type = RelationType.SPLIT.value
        elif in_counts.get(e["j"], 0) > 1:
            rel_type = RelationType.MERGE.value
        else:
            rel_type = RelationType.SUCCESSOR.value
        edge_geom = Polyline3D(
            points=np.array(
                [[e["p_a"][0], e["p_a"][1], 0.0], [e["p_b"][0], e["p_b"][1], 0.0]],
                dtype=np.float64,
            ),
            frame="utm",
        )
        edges.append(
            MapElement(
                element_type=ElementType.RELATION,
                geometry=edge_geom,
                attributes={
                    "relation_type": rel_type,
                    "endpoints_utm": [
                        [float(e["p_a"][0]), float(e["p_a"][1])],
                        [float(e["p_b"][0]), float(e["p_b"][1])],
                    ],
                },
                confidence=1.0 - e["dist"] / proximity_m,
                source=source,
            )
        )
    return edges


def _normalize2(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    if n < 1e-6:
        return np.array([0.0, 1.0], dtype=np.float64)
    return v / n


__all__ = ["RoadTopologyHead"]
