"""Branch and Head abstract base classes.

Two reference branches subclass ``Branch``: the 2.5D BEV branch and the 3D point-cloud branch.
Both compose a backbone + multiple ``Head``s; each head emits a list of ``MapElement`` and
contributes a per-head loss term during training. The runner discovers branches and heads via
``core.registry`` — never imports them by class.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Iterable

import torch
from torch import nn

from core.element import MapElement
from core.element_types import ElementType
from data.sample import Sample


class Head(nn.Module, ABC):
    """Per-element-type detection head.

    Each head:
    - declares which ``ElementType``s it produces
    - consumes a feature map produced by the branch's backbone
    - emits ``list[MapElement]`` at inference time
    - returns a scalar loss at training time

    Heads must not import across branches. A 2.5D head may use anything from ``branches.2_5d`` and
    everything below ``branches.base``, but never from ``branches.3d``.
    """

    name: str
    output_element_types: tuple[ElementType, ...]

    def __init__(self) -> None:
        super().__init__()

    @abstractmethod
    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        """Run inference. Returns the elements detected by this head for this sample."""

    @abstractmethod
    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        """Compute the head's training loss against ``sample.gt_elements``.

        Should raise ``ValueError`` if ``sample.gt_elements is None``.
        """


class DetectorHead(Head):
    """Cross-branch base for binary "is X here?" detector heads.

    Concrete subclasses live in each branch's ``heads/base.py`` (e.g. ``BinaryDetectorHead`` for
    the BEV branch uses ``nn.Conv2d`` + pixel-to-UTM back-projection; a future ``VoxelDetectorHead``
    for the aerial branch will use ``nn.Conv3d`` + voxel-to-UTM back-projection).

    The shared contract: forward returns a single-channel logit tensor of branch-specific
    spatial shape; loss is ``training.losses.dice_bce_loss``.

    This base is a **marker** — it carries no implementation today, but it's the hook point for
    cross-branch behavior we'll add later (e.g., a uniform `freeze_detector()` helper for
    active-learning fine-tunes).
    """

    pass


class ClassifierHead(Head):
    """Cross-branch base for per-class binary classifier heads.

    Concrete subclasses (BEV / voxel) hold a per-class ``nn.ModuleDict`` of independent
    classifiers — **no softmax coupling**. Adding a new class registers a new sub-module;
    fine-tuning that class only adjusts its own weights.

    Provides a uniform per-class freeze API used by ``training/head_finetuner.py`` so the
    fine-tuner doesn't need to know which subclass it's working with.
    """

    classes: list[str] = []

    def freeze_all_except_class(self, class_name: str) -> None:
        """Freeze every learnable parameter except those needed to update ``class_name``.

        Default implementation expects a ``self.classifier`` attribute exposing
        ``freeze_all_except`` (matches the contract of
        ``branches.ground.heads._classifier.PerClassClassifier``). Subclasses can override if
        they manage class-specific parameters elsewhere.
        """
        classifier = getattr(self, "classifier", None)
        if classifier is None or not hasattr(classifier, "freeze_all_except"):
            raise NotImplementedError(
                f"{type(self).__name__} doesn't expose a per-class classifier — "
                "override freeze_all_except_class to define how to freeze parameters."
            )
        classifier.freeze_all_except(class_name)


class QueryHead(nn.Module, ABC):
    """Phase-1 multi-modal head base class.

    A ``QueryHead`` is the unit of detection for one element type — owns its own learnable
    queries, declares which modalities those queries cross-attend to via ``attend_to``, and
    decodes fused queries into ``MapElement``s.

    The signature is **multi-modal-shaped from day one**: ``forward_inference`` and
    ``compute_loss`` take ``features_per_branch: dict[str, torch.Tensor]`` keyed by branch
    name. With single-modality (Phase 1) every head's body just pulls
    ``features_per_branch["ground"]`` and proceeds; when Phase 4 plugs in aerial + camera
    branches, only ``attend_to`` lists change — the dispatch shape is unchanged.

    Replaces the legacy ``DetectorHead`` / ``ClassifierHead`` ABCs (which take
    ``features: Tensor``); those stay alive in PR-3a as the existing concrete heads under
    ``branches/ground/heads/`` still subclass them. PR-3c deletes the legacy ABCs after every
    head is migrated.
    """

    name: str
    output_element_types: tuple[ElementType, ...]
    attend_to: list[str] = ["ground"]

    def __init__(self) -> None:
        super().__init__()

    @abstractmethod
    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        """Run inference using the cross-modal feature dict. Returns this head's elements."""

    @abstractmethod
    def compute_loss(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> torch.Tensor:
        """Compute the head's training loss against ``sample.gt_elements``.

        Should raise ``ValueError`` if ``sample.gt_elements is None``.
        """

    def freeze_all_except_class(self, class_name: str) -> None:
        """Freeze every learnable parameter except those needed to update ``class_name``.

        Default implementation expects a ``self.classifier`` attribute exposing
        ``freeze_all_except`` (matches the contract of
        ``heads._classifier.PerClassClassifier``). Subclasses without per-class weights
        should override this.
        """
        classifier = getattr(self, "classifier", None)
        if classifier is None or not hasattr(classifier, "freeze_all_except"):
            raise NotImplementedError(
                f"{type(self).__name__} doesn't expose a per-class classifier — "
                "override freeze_all_except_class to define how to freeze parameters."
            )
        classifier.freeze_all_except(class_name)


class Branch(nn.Module, ABC):
    """A detection branch — backbone + multiple heads.

    The backbone runs once per sample; each enabled head consumes the resulting features. The
    runner calls ``forward(sample)`` at inference and ``compute_loss(sample)`` at training.

    Subclasses declare ``requires`` — the list of ``Sample`` field names the branch reads
    (e.g. ``["bev_image"]`` for the ground branch, ``["voxel_grid"]`` for the aerial branch).
    The trainer auto-configures the dataset's ``enable_*`` flags from this list and refuses
    to start a run when a required field would arrive empty.

    Subclasses also declare ``modality`` — the short alias used as a key in the
    ``features_per_branch`` dict that heads receive. ``QueryHead.attend_to`` lists modality
    aliases; the dispatch finds matching branches by ``Branch.modality``. Defaults to
    ``Branch.name`` if not overridden, but concrete branches should set it explicitly to
    decouple modality identity from the registry name (e.g. ``GroundBranch.name='ground_2_5d'``
    but ``GroundBranch.modality='ground'``).
    """

    name: str
    modality: str = ""
    requires: list[str] = []

    def __init__(self, enabled_heads: Iterable[str]) -> None:
        super().__init__()
        self.enabled_heads: list[str] = list(enabled_heads)
        self.heads: nn.ModuleDict = nn.ModuleDict()

    def register_head(self, head: Head) -> None:
        """Attach a head to this branch. Heads not in ``enabled_heads`` are silently skipped."""
        if head.name not in self.enabled_heads:
            return
        self.heads[head.name] = head

    @abstractmethod
    def forward_features(self, sample: Sample) -> torch.Tensor:
        """Extract a per-branch feature map from ``sample`` for downstream heads.

        Returns the modality-specific encoded representation (e.g. SegFormer features for the
        ground branch, voxel-encoder features for the aerial branch). Heads receive this as
        their first argument and back-project to ``MapElement`` outputs themselves. The
        contract is shape-agnostic at the ABC level — concrete branches commit to a shape
        their heads understand (``(B, C, H, W)`` for the ground branch).

        This is the entry point Phase 1's cross-modal fusion will dispatch over: the trainer
        calls ``forward_features`` once per branch per batch, then dispatches the resulting
        ``{branch_name: features}`` dict to every head with that branch in its ``attend_to``.
        """

    def forward(self, sample: Sample) -> list[MapElement]:
        """Inference path: ``forward_features`` → enabled heads → flat ``MapElement`` list.

        Default implementation builds a single-modality ``features_per_branch`` dict
        keyed by ``self.modality`` and dispatches to each registered head's
        ``forward_inference(features_per_branch, sample)``. PR-3c moves this dispatch
        out to the pipeline runner; until then, this default keeps the runner working
        unchanged.

        **Branch attribution**: heads emit elements with ``SourceInfo.branch=""`` because
        a head can be dispatched-owned by different branches in different pipelines.
        The dispatcher (here for now, the pipeline runner from PR-3c onward) post-stamps
        ``SourceInfo.branch=self.name`` on every emitted element. This keeps heads
        modality-agnostic at the call site — when Phase 4 lands multi-modal heads, the
        dispatch-owner stamp still correctly attributes provenance to the single owning
        branch (the one whose ``forward()`` the runner called).
        """
        from dataclasses import replace

        features = self.forward_features(sample)
        modality_key = self.modality or self.name
        features_per_branch: dict[str, torch.Tensor] = {modality_key: features}
        elements: list[MapElement] = []
        for head in self.heads.values():
            for el in head.forward_inference(features_per_branch, sample):
                if el.source is not None and not el.source.branch:
                    el.source = replace(el.source, branch=self.name)
                elements.append(el)
        return elements

    @abstractmethod
    def compute_loss(self, sample: Sample) -> dict[str, torch.Tensor]:
        """Training path: per-head loss tensors keyed by head name (so trainers can weight them)."""

    def load_weights(self, ckpt_dir: Path) -> None:
        """Load per-head checkpoints from ``<ckpt_dir>/<branch.name>/<head_name>.pt``.

        Concrete subclasses can override if they need branch-specific behavior, but the default
        per-head iteration covers everything we have today. Uses
        ``training.checkpoints.load_checkpoint`` so the path / file conventions live in one place.
        """
        from training.checkpoints import load_checkpoint

        for head_name, head in self.heads.items():
            load_checkpoint(head, ckpt_dir, branch=self.name, head=head_name, strict=False)

    def fine_tune_head(self, head_name: str, training_db: Any) -> None:
        """Active-learning hook: fine-tune one head from review-feedback samples in the training DB.

        Default implementation raises NotImplementedError — concrete branches can opt in.
        """
        raise NotImplementedError(f"{self.name} does not implement per-head fine-tuning yet")


__all__ = ["Branch", "ClassifierHead", "DetectorHead", "Head", "QueryHead"]
