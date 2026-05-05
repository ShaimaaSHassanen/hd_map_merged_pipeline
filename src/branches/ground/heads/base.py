"""Base class for 2.5D ground-branch heads + shared inference utilities."""
from __future__ import annotations

from typing import Any

import numpy as np
import torch
from torch import nn

from branches.base import ClassifierHead, DetectorHead, Head
from branches.ground.heads._classifier import PerClassClassifier
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.sample import Sample
from loaders.bev_image import BEV_HALF_EXTENT_M, BEV_RESOLUTION_M


class GroundHead(Head):
    """Common base for ground-branch heads.

    Concrete heads consume the SegFormer-decoded feature map ``(B, C, H, W)`` and emit
    ``MapElement`` objects in UTM (after back-projecting from BEV pixel coordinates using
    the sample's pose).

    Provides:
    - ``branch_name`` — the registry name of the owning branch (``ground_2_5d``). Useful for
      per-branch operations (checkpoint paths, fine-tuner routing, …) without parsing the
      colon-separated head registry key.
    - ``bev_pixel_to_utm`` — shared back-projection from BEV pixel ``(row, col)`` to UTM
      ``(x, y)``. Inverse of ``targets.utm_to_bev_pixels``.
    """

    branch_name: str = "ground_2_5d"

    @staticmethod
    def bev_pixel_to_utm(pixel: tuple[int, int], pose) -> tuple[float, float]:
        """Inverse of ``branches.ground.targets.utm_to_bev_pixels`` for a single ``(row, col)``."""
        row, col = pixel
        x_vrf = BEV_HALF_EXTENT_M - row * BEV_RESOLUTION_M
        y_vrf = BEV_HALF_EXTENT_M - col * BEV_RESOLUTION_M
        yaw_rad = np.deg2rad(pose.yaw_deg)
        cos_y, sin_y = np.cos(yaw_rad), np.sin(yaw_rad)
        dx = cos_y * x_vrf - sin_y * y_vrf
        dy = sin_y * x_vrf + cos_y * y_vrf
        return float(pose.x_utm + dx), float(pose.y_utm + dy)


class BinaryDetectorHead(GroundHead, DetectorHead):
    """BEV concrete implementation of :class:`branches.base.DetectorHead`.

    Reusable base for the three single-channel binary detectors (curbs, line-detector,
    polygon-detector). Uses ``nn.Conv2d`` on the SegFormer feature map and
    ``elements_from_mask`` for BEV-pixel→UTM back-projection at inference.

    Subclasses declare ``name``, ``output_element_types``, ``element_type`` (the type to
    attach to emitted MapElements), and optionally override ``min_pixels``. The forward,
    inference, and (placeholder) compute_loss methods are inherited.
    """

    element_type: ElementType
    min_pixels: int = 80  # default; overridable per subclass and per YAML config

    def __init__(self, in_channels: int = 256, min_pixels: int | None = None) -> None:
        super().__init__()
        self.in_channels = in_channels
        if min_pixels is not None:
            self.min_pixels = int(min_pixels)
        self.head = nn.Conv2d(in_channels, 1, kernel_size=1)

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        """Return per-pixel logits ``(B, 1, H, W)``."""
        return self.head(features)

    def forward_inference(self, features: torch.Tensor, sample: Sample) -> list[MapElement]:
        logits = self.forward(features)
        prob = torch.sigmoid(logits)[0, 0].detach().cpu().numpy()
        return elements_from_mask(
            prob_mask=prob,
            sample=sample,
            element_type=self.element_type,
            source=SourceInfo(branch=self.branch_name, head=self.name, sample_id=sample.key),
            min_pixels=self.min_pixels,
        )

    def compute_loss(self, features: torch.Tensor, sample: Sample) -> torch.Tensor:
        raise NotImplementedError("Use branch.compute_loss_batch for batched supervised training")


class PerClassClassifierHead(GroundHead, ClassifierHead):
    """BEV concrete implementation of :class:`branches.base.ClassifierHead`.

    Reusable base for the two per-class classifier heads (line, polygon). Holds a
    :class:`PerClassClassifier` of independent binary heads (no softmax coupling) and uses
    ``elements_from_mask`` for inference back-projection. Subclasses declare ``name``,
    ``output_element_types``, ``element_type``, and ``default_classes``. ``min_pixels`` can be
    overridden.

    The cross-branch ``ClassifierHead.freeze_all_except_class`` API works out-of-the-box:
    ``self.classifier`` is the ``PerClassClassifier`` it expects.
    """

    element_type: ElementType
    default_classes: list[str] = []
    min_pixels: int = 40  # default; overridable per subclass and per YAML config

    def __init__(
        self,
        in_channels: int = 256,
        classes: list[str] | None = None,
        min_pixels: int | None = None,
    ) -> None:
        super().__init__()
        self.in_channels = in_channels
        if min_pixels is not None:
            self.min_pixels = int(min_pixels)
        self.classes: list[str] = list(classes or self.default_classes)
        self.classifier = PerClassClassifier(in_channels=in_channels, class_names=self.classes)

    def forward(self, features: torch.Tensor) -> dict[str, torch.Tensor]:
        """Return ``{class_name: per-pixel logits (B, 1, H, W)}``."""
        return self.classifier(features)

    def forward_inference(self, features: torch.Tensor, sample: Sample) -> list[MapElement]:
        out: list[MapElement] = []
        per_class_logits = self.forward(features)
        source = SourceInfo(branch=self.branch_name, head=self.name, sample_id=sample.key)
        for cls_name, logits in per_class_logits.items():
            prob = torch.sigmoid(logits)[0, 0].detach().cpu().numpy()
            out.extend(
                elements_from_mask(
                    prob_mask=prob,
                    sample=sample,
                    element_type=self.element_type,
                    source=source,
                    extra_attributes={"kind": cls_name},
                    min_pixels=self.min_pixels,
                )
            )
        return out

    def compute_loss(self, features: torch.Tensor, sample: Sample) -> torch.Tensor:
        raise NotImplementedError("Use branch.compute_loss_batch for batched supervised training")


def elements_from_mask(
    prob_mask: np.ndarray,
    sample: Sample,
    element_type: ElementType,
    source: SourceInfo,
    extra_attributes: dict[str, Any] | None = None,
    threshold: float = 0.5,
    min_pixels: int = 40,
) -> list[MapElement]:
    """Convert a per-pixel probability mask to ``MapElement`` polylines (MVP).

    Connected-component decomposition. For each component above ``min_pixels``:
    - Compute the bounding box's longest dimension and use it as the line direction.
    - Emit a 2-vertex polyline at the component centroid extending along that direction,
      back-projected to UTM via ``sample.sample_pose``.

    This is a coarse MVP — just enough to round-trip output through fusion / export. A real
    implementation would do skeletonization → polyline tracing for fidelity.
    """
    out: list[MapElement] = []
    binary = prob_mask >= threshold
    if not binary.any():
        return out

    components = _connected_components(binary)
    pose = sample.sample_pose
    for comp_pixels, comp_score in components:
        if len(comp_pixels) < min_pixels:
            continue
        # Bounding box; use the longer side as direction.
        rows = comp_pixels[:, 0]
        cols = comp_pixels[:, 1]
        r_min, r_max = int(rows.min()), int(rows.max())
        c_min, c_max = int(cols.min()), int(cols.max())
        if (r_max - r_min) >= (c_max - c_min):
            p_a = (r_min, (c_min + c_max) // 2)
            p_b = (r_max, (c_min + c_max) // 2)
        else:
            p_a = ((r_min + r_max) // 2, c_min)
            p_b = ((r_min + r_max) // 2, c_max)

        utm_a = GroundHead.bev_pixel_to_utm(p_a, pose)
        utm_b = GroundHead.bev_pixel_to_utm(p_b, pose)
        polyline = Polyline3D(
            points=np.array([[utm_a[0], utm_a[1], 0.0], [utm_b[0], utm_b[1], 0.0]], dtype=np.float64),
            frame="utm",
        )
        attrs: dict[str, Any] = dict(extra_attributes or {})
        el = MapElement(
            element_type=element_type,
            geometry=polyline,
            attributes=attrs,
            confidence=float(comp_score),
            source=source,
        )
        out.append(el)
    return out


def _connected_components(binary_mask: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """Pure-numpy 4-connected components. Returns ``[(pixels(N,2), mean_score), …]``."""
    h, w = binary_mask.shape
    out: list[tuple[np.ndarray, float]] = []
    visited = np.zeros_like(binary_mask, dtype=bool)
    stack: list[tuple[int, int]] = []
    for sr in range(h):
        for sc in range(w):
            if not binary_mask[sr, sc] or visited[sr, sc]:
                continue
            stack.append((sr, sc))
            comp_rows: list[int] = []
            comp_cols: list[int] = []
            while stack:
                r, c = stack.pop()
                if r < 0 or r >= h or c < 0 or c >= w or visited[r, c] or not binary_mask[r, c]:
                    continue
                visited[r, c] = True
                comp_rows.append(r)
                comp_cols.append(c)
                stack.append((r + 1, c))
                stack.append((r - 1, c))
                stack.append((r, c + 1))
                stack.append((r, c - 1))
            pixels = np.stack([np.array(comp_rows, dtype=np.int32), np.array(comp_cols, dtype=np.int32)], axis=1)
            # Component score = average mask probability over its pixels — but we only have the
            # binary mask here. Use 1.0 as a placeholder; callers can refine.
            out.append((pixels, 1.0))
    return out


__all__ = ["GroundHead", "elements_from_mask"]
