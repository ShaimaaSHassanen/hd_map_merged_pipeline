"""Reusable :class:`QueryHead` bases for ground-attending heads.

The new top-level head architecture (PR-3b) replaces ``branches.ground.heads.base``'s
``BinaryDetectorHead`` / ``PerClassClassifierHead`` with ``QueryHead``-derived equivalents
that:

- consume a multi-modal ``features_per_branch: dict[str, Tensor]`` instead of a single tensor,
- pull the ``"ground"`` modality from that dict at the top of every method,
- still expose a ``forward(features) -> raw_logits`` for the legacy
  ``GroundBranch.forward_batch`` / ``GroundBranch.compute_loss_batch`` path (PR-4 retires that
  call site and the legacy ``forward`` shim with it).

Concrete BEV heads (``CurbsHead``, ``MarkingLineDetectorHead``, etc.) subclass one of these
bases and just declare ``name``, ``output_element_types``, ``element_type`` (and for
classifiers, ``default_classes``).
"""
from __future__ import annotations

import torch
from torch import nn

from branches.base import QueryHead
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from data.sample import Sample
from heads._bev_utils import elements_from_mask
from heads._classifier import PerClassClassifier
from heads._constants import GROUND_MODALITY


class BEVBinaryDetectorQueryHead(QueryHead):
    """Single-channel "is X here?" detector over BEV features.

    Reusable base for the three single-channel binary detectors (curbs, line-detector,
    polygon-detector). Same architecture as the legacy
    ``branches.ground.heads.base.BinaryDetectorHead`` (1×1 ``nn.Conv2d`` on the SegFormer
    feature map) but speaks the multi-modal ``features_per_branch`` dict signature on the
    ``QueryHead`` API.
    """

    attend_to: list[str] = [GROUND_MODALITY]
    element_type: ElementType
    min_pixels: int = 80

    def __init__(self, in_channels: int = 256, min_pixels: int | None = None) -> None:
        super().__init__()
        self.in_channels = in_channels
        if min_pixels is not None:
            self.min_pixels = int(min_pixels)
        self.head = nn.Conv2d(in_channels, 1, kernel_size=1)

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        """Raw per-pixel logits ``(B, 1, H, W)``.

        Used by ``GroundBranch.forward_batch`` / ``compute_loss_batch`` for the batched
        train/val loss path. PR-4 retires this call site in favour of per-head
        ``compute_loss(features_per_branch, sample)`` dispatch.
        """
        return self.head(features)

    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        features = features_per_branch[GROUND_MODALITY]
        logits = self.forward(features)
        prob = torch.sigmoid(logits)[0, 0].detach().cpu().numpy()
        return elements_from_mask(
            prob_mask=prob,
            sample=sample,
            element_type=self.element_type,
            source=SourceInfo(branch="", head=self.name, sample_id=sample.key),
            min_pixels=self.min_pixels,
        )

    def compute_loss(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> torch.Tensor:
        raise NotImplementedError(
            "Use GroundBranch.compute_loss_batch for batched supervised training. "
            "PR-4 lifts loss computation into per-head dispatch."
        )


class BEVPerClassClassifierQueryHead(QueryHead):
    """Per-class binary classifier over BEV features (no softmax coupling).

    Reusable base for the two per-class classifier heads (line, polygon). Holds a
    :class:`heads._classifier.PerClassClassifier` of independent binary heads — adding a class
    registers a new sub-module, fine-tuning that class only adjusts its own weights.

    The :meth:`QueryHead.freeze_all_except_class` API works out-of-the-box:
    ``self.classifier`` is the ``PerClassClassifier`` it expects.
    """

    attend_to: list[str] = [GROUND_MODALITY]
    element_type: ElementType
    default_classes: list[str] = []
    min_pixels: int = 40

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
        """Per-class raw logits ``{class_name: (B, 1, H, W)}``."""
        return self.classifier(features)

    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        features = features_per_branch[GROUND_MODALITY]
        out: list[MapElement] = []
        per_class_logits = self.forward(features)
        source = SourceInfo(branch="", head=self.name, sample_id=sample.key)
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

    def compute_loss(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> torch.Tensor:
        raise NotImplementedError(
            "Use GroundBranch.compute_loss_batch for batched supervised training. "
            "PR-4 lifts loss computation into per-head dispatch."
        )

    def named_subcomponents(self):
        """Per-class layout: each ``nn.Conv2d`` becomes its own checkpoint file.

        Phase-7 active-learning use case: re-train just one class's weights on review
        feedback and ship the single-class delta as ``heads/<head_name>/<class_name>.pt``
        without disturbing the others. Subcomponents exhaust the head's weights — there are
        no shared layers in this architecture today (the classifier IS the per-class convs);
        if a future variant adds shared layers it must yield them here too.
        """
        return self.classifier.named_class_modules()


__all__ = [
    "BEVBinaryDetectorQueryHead",
    "BEVPerClassClassifierQueryHead",
]
