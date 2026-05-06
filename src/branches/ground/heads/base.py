"""Base class for 2.5D ground-branch heads + shared inference utilities.

PR-3a moved ``bev_pixel_to_utm`` and ``elements_from_mask`` to ``src/heads/_bev_utils.py``
(the canonical home — see [src/heads/_bev_utils.py](../../../heads/_bev_utils.py)). This file
re-exports them so existing imports keep working until PR-3c retires the legacy directory.
"""
from __future__ import annotations

import torch
from torch import nn

from branches.base import ClassifierHead, DetectorHead, Head
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from data.sample import Sample
from heads._bev_utils import bev_pixel_to_utm, elements_from_mask
from heads._classifier import PerClassClassifier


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
      ``(x, y)``. Thin wrapper over the canonical
      :func:`heads._bev_utils.bev_pixel_to_utm`.
    """

    branch_name: str = "ground_2_5d"

    bev_pixel_to_utm = staticmethod(bev_pixel_to_utm)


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


__all__ = [
    "BinaryDetectorHead",
    "GroundHead",
    "PerClassClassifierHead",
    "bev_pixel_to_utm",
    "elements_from_mask",
]
