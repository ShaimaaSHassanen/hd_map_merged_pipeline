"""Branch and Head abstract base classes.

Concrete branches (``GroundBranch``, ``AerialBranch``, future ``CameraBranch``) subclass
``Branch`` to provide a per-modality feature extractor. Heads are now top-level
(``src/heads/``) and subclass :class:`QueryHead`; the runner dispatches features to heads
keyed by ``QueryHead.attend_to`` matching against ``Branch.modality``.

The legacy ``Head`` / ``DetectorHead`` / ``ClassifierHead`` ABCs (and the
``Branch.register_head`` / ``enabled_heads`` machinery) were retired in PR-3c when the
``branches/ground/heads/`` directory came down. ``QueryHead`` is the only head ABC.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator

import torch
from torch import nn

from core.element import MapElement, stamp_source_branch_if_unset
from core.element_types import ElementType
from data.sample import Sample


class Head(nn.Module):
    """Legacy marker base — retained ONLY for aerial heads under ``src/branches/aerial/heads/``.

    These heads were skeletons in Phase 0 and are not actively dispatched (``AerialBranch.forward_features``
    raises ``NotImplementedError``). Phase 4 migrates them to :class:`QueryHead` and this base
    goes away. Don't add new subclasses — use :class:`QueryHead` for any new head.
    """

    pass


class QueryHead(nn.Module, ABC):
    """Phase-1 multi-modal head base class.

    A ``QueryHead`` is the unit of detection for one element type — owns its own learnable
    queries, declares which modalities those queries cross-attend to via ``attend_to``, and
    decodes fused queries into ``MapElement``s.

    The signature is **multi-modal-shaped from day one**: ``forward_inference`` and
    ``compute_loss`` take ``features_per_branch: dict[str, torch.Tensor]`` keyed by
    ``Branch.modality``. With single-modality (Phase 1) every head's body just pulls
    ``features_per_branch["ground"]`` and proceeds; when Phase 4 plugs in aerial + camera
    branches, only ``attend_to`` lists change — the dispatch shape is unchanged.

    Heads emit ``MapElement(source=SourceInfo(branch="", ...))``; the dispatching branch /
    runner post-stamps ``branch=branch.name`` so heads stay modality-agnostic and don't bake
    in their dispatch-owner's registry name.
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

    def named_subcomponents(self) -> Iterator[tuple[str, nn.Module]]:
        """Yield ``(sub_name, module)`` when the head has independently-checkpointable parts.

        Default returns empty (single-file heads). Override on heads whose weight sets are
        meant to round-trip independently — typically per-class classifier heads in the
        detect-then-classify ground-marking architecture, where each class is its own
        ``nn.Conv2d`` with no softmax coupling and Phase 7's active-learning loop wants to
        ship a single class's update without touching the others.

        **Contract**: when a head yields any subcomponents, the trainer saves *only* the
        yielded submodules under ``<ckpt_dir>/heads/<head_name>/<sub_name>.pt`` and skips
        writing the bundled ``<ckpt_dir>/heads/<head_name>.pt``. Submodules must
        therefore exhaust the head's weight-bearing modules — a head with shared layers
        before the per-class branches needs to yield those too, otherwise their weights
        are silently lost on save / load.
        """
        return iter(())


class Branch(nn.Module, ABC):
    """A detection branch — a per-modality feature extractor.

    Branches no longer own heads after PR-3c — heads live at top level under ``src/heads/``
    and the runner / trainer dispatches features to them by ``QueryHead.attend_to`` matching
    ``Branch.modality``. The ``self.heads`` ``ModuleDict`` is retained as a transitional
    container that the trainer's ``compute_loss_batch`` and ``_save_all_heads`` still rely on
    until PR-5 lifts the dispatch out; concrete branches populate it directly in ``__init__``.

    Subclasses declare:

    - ``name`` — registry key (e.g. ``ground_2_5d``).
    - ``modality`` — short alias matching ``QueryHead.attend_to`` entries (e.g. ``ground``).
    - ``requires: list[str]`` — Sample fields the branch reads. The trainer auto-configures
      the dataset's ``enable_*`` flags and refuses to start when a required field is empty.
    """

    name: str
    modality: str = ""
    requires: list[str] = []

    def __init__(self) -> None:
        super().__init__()
        self.heads: nn.ModuleDict = nn.ModuleDict()

    @abstractmethod
    def forward_features(self, sample: Sample) -> torch.Tensor:
        """Extract a per-branch feature map from ``sample`` for downstream heads.

        Returns the modality-specific encoded representation (e.g. SegFormer features for the
        ground branch, voxel-encoder features for the aerial branch). The contract is
        shape-agnostic at the ABC level — concrete branches commit to a shape their heads
        understand (``(B, C, H, W)`` for the ground branch).

        Phase 1's cross-modal fusion dispatches over this entry point: the trainer / runner
        calls ``forward_features`` once per branch per batch, then dispatches the resulting
        ``{branch.modality: features}`` dict to every head with that modality in its
        ``attend_to``.
        """

    def forward(self, sample: Sample) -> list[MapElement]:
        """Single-branch inference path — kept as a transitional shim for ``trainer.validate``.

        The pipeline runner does its own feature-centric dispatch over a list of branches +
        a top-level head list (see ``pipeline/runner.py``). This default ``forward`` is only
        used by ``training.trainer_base.BranchTrainer.validate`` until PR-5 lifts the trainer
        dispatch out too. After PR-5 this method goes away.

        Builds a single-modality ``features_per_branch`` dict keyed by ``self.modality`` (or
        ``self.name`` fallback), dispatches to each registered head's
        ``forward_inference(features_per_branch, sample)``, and post-stamps
        ``SourceInfo.branch=self.name`` on emitted elements with empty branch fields.
        """
        features = self.forward_features(sample)
        modality_key = self.modality or self.name
        features_per_branch: dict[str, torch.Tensor] = {modality_key: features}
        elements: list[MapElement] = []
        for head in self.heads.values():
            elements.extend(
                stamp_source_branch_if_unset(
                    list(head.forward_inference(features_per_branch, sample)),
                    self.name,
                )
            )
        return elements

    @abstractmethod
    def compute_loss(self, sample: Sample) -> dict[str, torch.Tensor]:
        """Training path: per-head loss tensors keyed by head name (so trainers can weight them)."""

    def named_components(self) -> Iterator[tuple[str, str, nn.Module]]:
        """Yield ``(category, name, module)`` triples for each trainable component this branch owns.

        PR-4's checkpoint contract: the trainer iterates this to know what to save / load
        under ``checkpoints/<category>/<name>.pt``. Default implementation yields the
        backbone (when present) under ``("backbones", self.name, self.backbone)``; concrete
        branches with multiple parameter-bearing modules override.

        Heads, fusion, and decoders are *not* owned by branches — they live at the trainer /
        runner level under their own categories (``heads``, ``fusion``, ``decoders``) and are
        registered via the trainer's ``top_level_components`` dict. See
        :class:`training.trainer_base.BranchTrainer`.
        """
        backbone = getattr(self, "backbone", None)
        if backbone is not None:
            yield ("backbones", self.name, backbone)


def resolve_owning_branch(head: QueryHead, branches: list[Branch]) -> Branch | None:
    """Pick the dispatch-owning branch for a head.

    Phase 1 (single-modality) returns the first branch whose ``modality`` (or ``name``
    fallback) appears in the head's ``attend_to`` list. Phase 4's multi-modal heads will
    likely want an enriched return type (``list[Branch]``) — this function is the seam.

    Returns ``None`` when no branch matches; the caller is responsible for handling that
    (typically by skipping the post-stamp via :func:`core.element.stamp_source_branch_if_unset`).
    """
    by_modality = {(getattr(b, "modality", "") or b.name): b for b in branches}
    for modality in getattr(head, "attend_to", []) or []:
        if modality in by_modality:
            return by_modality[modality]
    return None


__all__ = ["Branch", "Head", "QueryHead", "resolve_owning_branch"]
