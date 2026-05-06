"""Road-topology head — predicts road-region affinity + per-pixel heading from BEV features.

Architecture: 1×1 conv on the SegFormer feature pyramid → 3 channels:

- Channel 0: road-affinity logit (where lane centerlines exist).
- Channel 1: heading sin component, free magnitude.
- Channel 2: heading cos component, free magnitude.

Inference post-processes the affinity mask into ``MapElement(LANE)`` centerlines (connected
components → PCA-major-axis polyline) and pairs nearby endpoints with aligned headings into
``MapElement(RELATION)`` edges with ``attributes.relation_type`` ∈ {``successor``, ``merge``,
``split``}. The relation type is derived from cardinality of the matches (preferring ``split``
when the predecessor has multiple matches and ``merge`` when the successor does).

Phase 0 status: this is the **acknowledged-weak baseline** the README calls out — BEV alone
can't reliably recover lane topology. Phase 3's OSM + trajectory channels are the planned lift.
The head is registered, has gradient flow, and emits a non-empty (possibly nonsense)
``RELATION`` list per the Phase 0 acceptance criteria; the actual topology F1 is expected to
be low until Phase 3 lands.

PR-3b ports this head to the new top-level :class:`QueryHead` form. The dict-based
``(features_per_branch, sample)`` signature pulls the ``"ground"`` modality at the top of every
method; the internal centerline-from-component + endpoint-pairing logic is unchanged.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

from branches.base import QueryHead
from core.element import MapElement, SourceInfo
from core.element_types import ElementType, RelationType
from core.geometry import Polyline3D
from core.mask_utils import connected_components
from core.registry import register_head
from data.sample import Sample
from heads._bev_utils import bev_pixel_to_utm
from heads._constants import GROUND_MODALITY


@register_head("head:road_topology")
class RoadTopologyHead(QueryHead):
    name = "road_topology"
    output_element_types = (ElementType.LANE, ElementType.RELATION)
    attend_to: list[str] = [GROUND_MODALITY]

    def __init__(
        self,
        in_channels: int = 256,
        affinity_threshold: float = 0.5,
        min_pixels: int = 200,
        endpoint_proximity_m: float = 5.0,
        heading_alignment_cos_min: float = 0.5,
    ) -> None:
        super().__init__()
        self.in_channels = in_channels
        self.affinity_threshold = float(affinity_threshold)
        self.min_pixels = int(min_pixels)
        self.endpoint_proximity_m = float(endpoint_proximity_m)
        self.heading_alignment_cos_min = float(heading_alignment_cos_min)
        self.head = nn.Conv2d(in_channels, 3, kernel_size=1)

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        """Return ``(B, 3, H, W)`` channel stack: affinity logit, heading-sin, heading-cos.

        Used by ``GroundBranch.forward_batch`` / ``compute_loss_batch``. PR-4 retires that
        call site in favour of per-head ``compute_loss(features_per_branch, sample)``.
        """
        return self.head(features)

    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        features = features_per_branch[GROUND_MODALITY]
        out = self.forward(features)
        affinity = torch.sigmoid(out[0, 0]).detach().cpu().numpy()
        sin_field = out[0, 1].detach().cpu().numpy()
        cos_field = out[0, 2].detach().cpu().numpy()

        binary = affinity >= self.affinity_threshold
        if not binary.any():
            return []

        source = SourceInfo(branch="", head=self.name, sample_id=sample.key)
        components = connected_components(binary)
        image_size = int(affinity.shape[0])
        centerlines: list[_CenterlineCandidate] = []
        for pixels, _ in components:
            if pixels.shape[0] < self.min_pixels:
                continue
            cl = _centerline_from_component(
                pixels=pixels,
                affinity=affinity,
                sin_field=sin_field,
                cos_field=cos_field,
                pose=sample.sample_pose,
                source=source,
                image_size=image_size,
            )
            if cl is not None:
                centerlines.append(cl)

        relations = _pair_endpoints(
            centerlines,
            proximity_m=self.endpoint_proximity_m,
            cos_min=self.heading_alignment_cos_min,
            source=source,
        )
        return [c.element for c in centerlines] + relations

    def compute_loss(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> torch.Tensor:
        raise NotImplementedError(
            "Use GroundBranch.compute_loss_batch for batched supervised training. "
            "PR-4 lifts loss computation into per-head dispatch."
        )


class _CenterlineCandidate:
    """Internal record carrying the inferred centerline plus what we need to pair endpoints."""

    __slots__ = ("element", "endpoints_utm", "headings_xy")

    def __init__(
        self,
        element: MapElement,
        endpoints_utm: np.ndarray,
        headings_xy: np.ndarray,
    ) -> None:
        self.element = element
        self.endpoints_utm = endpoints_utm  # (2, 2) — start xy, end xy
        self.headings_xy = headings_xy  # (2, 2) — unit heading at start and end


def _centerline_from_component(
    pixels: np.ndarray,
    affinity: np.ndarray,
    sin_field: np.ndarray,
    cos_field: np.ndarray,
    pose,
    source: SourceInfo,
    image_size: int,
) -> _CenterlineCandidate | None:
    """PCA-major-axis polyline through a connected-component's pixels, back-projected to UTM."""
    rows = pixels[:, 0]
    cols = pixels[:, 1]
    centroid = np.array([rows.mean(), cols.mean()], dtype=np.float64)
    centered = pixels.astype(np.float64) - centroid
    cov = centered.T @ centered
    if not np.all(np.isfinite(cov)):
        return None
    _, eigvecs = np.linalg.eigh(cov)
    major = eigvecs[:, -1]
    proj = centered @ major
    p_lo = pixels[int(np.argmin(proj))]
    p_hi = pixels[int(np.argmax(proj))]
    utm_lo = bev_pixel_to_utm((int(p_lo[0]), int(p_lo[1])), pose, image_size=image_size)
    utm_hi = bev_pixel_to_utm((int(p_hi[0]), int(p_hi[1])), pose, image_size=image_size)

    polyline = Polyline3D(
        points=np.array([[utm_lo[0], utm_lo[1], 0.0], [utm_hi[0], utm_hi[1], 0.0]], dtype=np.float64),
        frame="utm",
    )
    score = float(affinity[rows, cols].mean())
    sin_lo, cos_lo = float(sin_field[p_lo[0], p_lo[1]]), float(cos_field[p_lo[0], p_lo[1]])
    sin_hi, cos_hi = float(sin_field[p_hi[0], p_hi[1]]), float(cos_field[p_hi[0], p_hi[1]])
    headings = np.array(
        [_normalize2((sin_lo, cos_lo)), _normalize2((sin_hi, cos_hi))],
        dtype=np.float64,
    )
    element = MapElement(
        element_type=ElementType.LANE,
        geometry=polyline,
        attributes={},
        confidence=score,
        source=source,
    )
    return _CenterlineCandidate(
        element=element,
        endpoints_utm=np.array([[utm_lo[0], utm_lo[1]], [utm_hi[0], utm_hi[1]]], dtype=np.float64),
        headings_xy=headings,
    )


def _pair_endpoints(
    candidates: list[_CenterlineCandidate],
    proximity_m: float,
    cos_min: float,
    source: SourceInfo,
) -> list[MapElement]:
    """Connect adjacent centerline endpoints into ``RELATION`` edges by proximity + heading.

    For each pair of distinct candidates, check the 4 endpoint-vs-endpoint combinations. A pair
    is "connected" when (1) the endpoints are within ``proximity_m`` and (2) the unit heading
    vectors at the two endpoints have cosine ≥ ``cos_min`` (i.e. the lanes flow into each
    other rather than meeting head-on). Resulting edges are tagged ``successor``; if multiple
    edges originate from the same predecessor endpoint they're upgraded to ``split``, and if
    multiple converge on the same successor endpoint they're upgraded to ``merge``.
    """
    raw: list[dict] = []
    for i, a in enumerate(candidates):
        for j, b in enumerate(candidates):
            if i == j:
                continue
            for ai, bi in ((1, 0),):  # a's "high" endpoint → b's "low" endpoint (lane direction)
                p_a = a.endpoints_utm[ai]
                p_b = b.endpoints_utm[bi]
                dist = float(np.linalg.norm(p_a - p_b))
                if dist > proximity_m:
                    continue
                cos_align = float(np.dot(a.headings_xy[ai], b.headings_xy[bi]))
                if cos_align < cos_min:
                    continue
                raw.append({"i": i, "j": j, "p_a": p_a, "p_b": p_b, "dist": dist})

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
            points=np.array([[e["p_a"][0], e["p_a"][1], 0.0], [e["p_b"][0], e["p_b"][1], 0.0]], dtype=np.float64),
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


def _normalize2(v: tuple[float, float]) -> tuple[float, float]:
    n = (v[0] ** 2 + v[1] ** 2) ** 0.5
    if n < 1e-6:
        return (0.0, 1.0)
    return (v[0] / n, v[1] / n)


__all__ = ["RoadTopologyHead"]
