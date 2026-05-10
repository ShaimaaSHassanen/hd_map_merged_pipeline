from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

CoordFrame = Literal["utm", "wgs84", "vrf"]


@dataclass(frozen=True)
class Point3D:
    """A single 3D point in a named coordinate frame."""

    x: float
    y: float
    z: float
    frame: CoordFrame = "utm"

    def as_array(self) -> np.ndarray:
        return np.array([self.x, self.y, self.z], dtype=np.float64)

    def representative_point(self) -> np.ndarray:
        """A single ``(3,)`` array representing this geometry's location — the point itself."""
        return self.as_array()

    def planar_envelope(self, padding: float = 0.5) -> tuple[float, float, float, float]:
        """An axis-aligned 2D ``(x_min, y_min, x_max, y_max)`` enclosing this geometry, padded.

        Used by spatial indices (shapely STRtrees) and cross-branch dedup. Padding ensures
        zero-area geometries (a single point) get a non-degenerate envelope.
        """
        return self.x - padding, self.y - padding, self.x + padding, self.y + padding


@dataclass(frozen=True)
class Polyline3D:
    """An ordered list of 3D points (e.g. lane line, curb segment, fence)."""

    points: np.ndarray  # shape (N, 3), float64
    frame: CoordFrame = "utm"

    def __post_init__(self) -> None:
        if self.points.ndim != 2 or self.points.shape[1] != 3:
            raise ValueError(f"Polyline3D points must be shape (N, 3); got {self.points.shape}")

    def representative_point(self) -> np.ndarray:
        """Centroid of the polyline's vertices (``(3,)`` array)."""
        return self.points.mean(axis=0)

    def planar_envelope(self, padding: float = 0.0) -> tuple[float, float, float, float]:
        xy = self.points[:, :2]
        x_min, y_min = xy.min(axis=0)
        x_max, y_max = xy.max(axis=0)
        if x_min == x_max:
            x_max += 1e-3
        if y_min == y_max:
            y_max += 1e-3
        return float(x_min - padding), float(y_min - padding), float(x_max + padding), float(y_max + padding)


@dataclass(frozen=True)
class Polygon3D:
    """A closed 3D polygon (e.g. polygon marking, construction-site outline)."""

    points: np.ndarray  # shape (N, 3), float64; first/last point need not be duplicated
    frame: CoordFrame = "utm"

    def __post_init__(self) -> None:
        if self.points.ndim != 2 or self.points.shape[1] != 3:
            raise ValueError(f"Polygon3D points must be shape (N, 3); got {self.points.shape}")

    def representative_point(self) -> np.ndarray:
        """Centroid of the polygon's vertices (``(3,)`` array)."""
        return self.points.mean(axis=0)

    def planar_envelope(self, padding: float = 0.0) -> tuple[float, float, float, float]:
        xy = self.points[:, :2]
        x_min, y_min = xy.min(axis=0)
        x_max, y_max = xy.max(axis=0)
        if x_min == x_max:
            x_max += 1e-3
        if y_min == y_max:
            y_max += 1e-3
        return float(x_min - padding), float(y_min - padding), float(x_max + padding), float(y_max + padding)


@dataclass(frozen=True)
class OrientedBox3D:
    """A 3D oriented box for boxy aerial elements (signs, lights).

    Yaw is in radians around the z-axis. For symmetric / orientation-ambiguous objects (e.g. signs
    detected from LiDAR alone), see THMA Eq. (3): the descriptor encodes ``cos(2φ), sin(2φ)`` to
    avoid the front/back ambiguity.
    """

    center: Point3D
    width: float
    height: float
    depth: float
    yaw: float = 0.0

    def corners(self) -> np.ndarray:
        """Return the 8 corner points in the box's frame, shape (8, 3)."""
        hw, hh, hd = self.width / 2, self.height / 2, self.depth / 2
        local = np.array(
            [
                [-hw, -hh, -hd],
                [+hw, -hh, -hd],
                [+hw, +hh, -hd],
                [-hw, +hh, -hd],
                [-hw, -hh, +hd],
                [+hw, -hh, +hd],
                [+hw, +hh, +hd],
                [-hw, +hh, +hd],
            ],
            dtype=np.float64,
        )
        c, s = np.cos(self.yaw), np.sin(self.yaw)
        rot = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
        return (rot @ local.T).T + self.center.as_array()

    def representative_point(self) -> np.ndarray:
        """The box center (``(3,)`` array)."""
        return self.center.as_array()

    def planar_envelope(self, padding: float = 0.1) -> tuple[float, float, float, float]:
        r = max(self.width, self.depth) / 2 + padding
        c = self.center
        return c.x - r, c.y - r, c.x + r, c.y + r


Geometry = Point3D | Polyline3D | Polygon3D | OrientedBox3D


@dataclass(frozen=True)
class BBox2D:
    """Axis-aligned 2D bounding box in UTM, used for region queries on the HD map."""

    x_min: float
    y_min: float
    x_max: float
    y_max: float

    def contains(self, x: float, y: float) -> bool:
        return self.x_min <= x <= self.x_max and self.y_min <= y <= self.y_max

    def expand(self, margin: float) -> BBox2D:
        return BBox2D(self.x_min - margin, self.y_min - margin, self.x_max + margin, self.y_max + margin)


@dataclass(frozen=True)
class CropExtent3D:
    """3D crop extents in VRF (x forward, y left, z up). Default values follow 3DHDNet §III-C."""

    x_min: float = -10.0
    x_max: float = 50.8
    y_min: float = -20.0
    y_max: float = 20.0
    z_min: float = -2.0
    z_max: float = 7.6

    def as_tuple(self) -> tuple[float, float, float, float, float, float]:
        return (self.x_min, self.x_max, self.y_min, self.y_max, self.z_min, self.z_max)


def arc_length_xy(pts: np.ndarray) -> float:
    """Total arc length of a polyline along its xy projection (z ignored).

    ``pts`` is ``(N, 2)`` or ``(N, 3+)`` — only the first two columns are used. Returns
    the sum of consecutive segment lengths, in the input's own units (metres for UTM).
    Returns ``0.0`` for fewer than 2 points.
    """
    if pts.shape[0] < 2:
        return 0.0
    return float(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1).sum())


def resample_by_arc_length(
    pts: np.ndarray,
    *,
    num_points: int | None = None,
    step: float | None = None,
    closed: bool = False,
) -> np.ndarray:
    """Resample a polyline by arc length. Single helper that subsumes the per-callsite
    "fixed N samples" / "fixed step in metres" variants used by GT target builders,
    aggregation cleanup, and stitching.

    Exactly one of ``num_points`` (count-based) or ``step`` (metric-based) must be set.
    ``closed=True`` treats the polyline as a polygon (appends a closing segment from
    the last vertex back to the first before resampling).

    The output preserves ``pts``'s dimensionality — ``(N, 2)`` input → ``(M, 2)`` output;
    ``(N, 3)`` input → ``(M, 3)`` output (interpolated z, no z preservation).
    """
    if (num_points is None) == (step is None):
        raise ValueError("specify exactly one of num_points or step")
    if pts.shape[0] < 2:
        return pts.copy()
    if closed:
        pts = np.vstack([pts, pts[:1]])
    diffs = np.diff(pts[:, :2], axis=0)
    seg_lens = np.linalg.norm(diffs, axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total = cum[-1]
    if total <= 0:
        return pts[:1].copy()
    if num_points is not None:
        n = max(2, int(num_points))
    else:
        n = max(2, int(np.ceil(total / step)) + 1)
    targets = np.linspace(0.0, total, n)
    out = np.stack(
        [np.interp(targets, cum, pts[:, d]) for d in range(pts.shape[1])],
        axis=1,
    )
    return out


def polygon_area_xy(pts: np.ndarray) -> float:
    """Shoelace area of a polygon over its xy projection (z ignored).

    ``pts`` is ``(N, 2)`` or ``(N, 3+)``. Returns the unsigned area in input² units
    (m² for UTM-metres input). Returns ``0.0`` for fewer than 3 vertices.
    """
    if pts.shape[0] < 3:
        return 0.0
    x, y = pts[:, 0], pts[:, 1]
    return float(0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def polyline_chamfer_xy(a: np.ndarray, b: np.ndarray) -> float:
    """Symmetric mean-min Chamfer distance between two polylines' xy projections.

    Mean of: (a → b) mean of min-distances, and (b → a) mean of min-distances. Used
    by per-class metric matching and by the aggregator's near-parallel-duplicate
    dedup. Returns ``inf`` for either-empty input.
    """
    if a.shape[0] == 0 or b.shape[0] == 0:
        return float("inf")
    diffs = a[:, None, :2] - b[None, :, :2]
    dists = np.sqrt((diffs ** 2).sum(axis=2))
    return float((dists.min(axis=1).mean() + dists.min(axis=0).mean()) / 2.0)


def unique_vertex_count(xy: np.ndarray, *, tol: float = 1.0) -> int:
    """Count distinct ``(x, y)`` rows in ``xy``, with two vertices treated as identical
    when both coords agree within ``tol`` (in the input's own units).

    Implementation snaps each coord to a ``tol``-spaced grid via ``np.round(xy / tol)`` and
    counts unique rows. ``tol`` choice is up to the caller — pixel-space callers pass
    ``1.0`` (1-pixel snap); UTM-metres callers pass something like ``1e-6`` (1 µm snap).

    Used to gate degenerate-polygon emission and IoU-metric construction: shapely's
    ``Polygon`` requires ≥3 unique vertices to build a closing linearring, so consumers
    check ``unique_vertex_count(xy) >= 3`` before constructing.
    """
    if xy.shape[0] == 0:
        return 0
    snapped = np.round(xy / tol).astype(np.int64)
    return int(np.unique(snapped, axis=0).shape[0])


__all__ = [
    "BBox2D",
    "CoordFrame",
    "CropExtent3D",
    "Geometry",
    "OrientedBox3D",
    "Point3D",
    "Polygon3D",
    "Polyline3D",
    "arc_length_xy",
    "polygon_area_xy",
    "polyline_chamfer_xy",
    "resample_by_arc_length",
    "unique_vertex_count",
]
