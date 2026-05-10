"""Branch and Head abstract base classes.

Concrete branches (``GroundBranch``, ``AerialBranch``, future ``CameraBranch``) subclass
``Branch`` to provide a per-modality feature extractor. Heads are top-level
(``src/heads/``) and subclass :class:`QueryHead`; the runner / trainer dispatches features
to heads keyed by ``QueryHead.attend_to`` matching against ``Branch.modality``.

The legacy ``Head`` / ``DetectorHead`` / ``ClassifierHead`` ABCs and the
``Branch.register_head`` / ``enabled_heads`` machinery were retired in PR-3c when the
``branches/ground/heads/`` directory came down. PR-5 retired the transitional
``Branch.heads`` ``ModuleDict``, ``Branch.forward()`` shim, and ``Branch.compute_loss`` ABC
along with ``GroundBranch.compute_loss_batch`` — branches are now pure feature extractors.
``QueryHead`` is the only head ABC.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator

import torch
from torch import nn

from core.element import MapElement
from core.element_types import ElementType
from data.sample import Sample


class Head(nn.Module):
    """Marker base retained ONLY for aerial heads under ``src/branches/aerial/heads/``.

    The aerial heads are skeletons today and not actively dispatched (``AerialBranch.forward_features``
    raises ``NotImplementedError``). Phase 1 migrates them to :class:`QueryHead` and this base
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
    ``Branch.modality``. With only the ground branch wired today every head's body just
    pulls ``features_per_branch["ground"]`` and proceeds; when aerial + camera branches
    plug in, only ``attend_to`` lists change — the dispatch shape is unchanged.

    Heads emit ``MapElement(source=SourceInfo(branch="", ...))``; the dispatching branch /
    runner post-stamps ``branch=branch.name`` so heads stay modality-agnostic and don't bake
    in their dispatch-owner's registry name.
    """

    name: str
    output_element_types: tuple[ElementType, ...]
    attend_to: list[str] = ["ground"]
    # Whether ``compute_loss`` / ``forward_inference`` actually read from
    # ``features_per_branch``. DETR-style heads cross-attend to backbone features and need
    # this True. Self-contained heads that own their own encoder (e.g. the SegFormer-based
    # unified-seg head) set this False so the trainer / runner can skip the branch
    # backbone forward entirely when no enabled head needs the result — that single
    # backbone pass dominates per-step time on the ground branch.
    requires_branch_features: bool = True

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

    def attended_modalities(self, features_per_branch: dict[str, torch.Tensor]) -> list[str]:
        """The subset of ``self.attend_to`` actually present in ``features_per_branch``.

        Heads gracefully degrade onto whichever subset of their declared modalities is
        available at dispatch time — a head with ``attend_to=["ground", "camera"]`` runs
        on a sample with only ground features by attending to ground alone. Returns the
        intersection in the head's declaration order so attention behaviour is
        deterministic.

        The trainer / runner pre-checks this; an empty list means the head can't run on
        this batch and is silently skipped (no entry in ``compute_batch_losses`` output,
        no element emission from ``forward_inference``).

        Heads with ``requires_branch_features=False`` are exempt from this gate — see the
        trainer's ``_dispatch_head`` and the runner equivalent — because they own their
        own encoder and don't need any branch's features to run.
        """
        return [m for m in self.attend_to if m in features_per_branch]

    def _require_gt_batch(self, samples: list[Sample]) -> None:
        """Validate ``samples`` for ``compute_loss``: non-empty + every sample has GT.

        Every concrete head's ``compute_loss`` opens with the same checks — empty list is a
        programmer error (target build needs at least one sample); inference-only samples
        (``gt_elements is None``) can't contribute to a supervised loss. Centralizing here
        keeps the error message + ``where=`` tag consistent across heads.
        """
        if not samples:
            raise ValueError("compute_loss requires a non-empty samples list")
        where = f"{type(self).__name__}.compute_loss"
        for s in samples:
            s.require_gt(where=where)

    def freeze_all_except_class(self, class_name: str) -> None:
        """Freeze every learnable parameter except those needed to update ``class_name``.

        Default implementation expects a ``self.classifier`` attribute exposing
        ``freeze_all_except`` (matches the contract of
        :class:`heads._classifier.PerClassClassifier`). Subclasses without per-class
        weights should override this.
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
        ``nn.Linear`` with no softmax coupling and the active-learning loop ships a single
        class's update without touching the others.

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

    Branches no longer own heads (PR-3c removed registration; PR-5 removed
    ``Branch.heads`` / ``Branch.forward`` / ``Branch.compute_loss``). Heads live at top
    level under ``src/heads/``; the runner / trainer dispatches features to them by
    ``QueryHead.attend_to`` matching ``Branch.modality``.

    Subclasses declare:

    - ``name`` — registry key (e.g. ``ground_2_5d``).
    - ``modality`` — short alias matching ``QueryHead.attend_to`` entries (e.g. ``ground``).
    - ``requires: list[str]`` — Sample fields the branch reads. The trainer auto-configures
      the dataset's ``enable_*`` flags and refuses to start when a required field is empty.
    """

    name: str
    modality: str = ""
    requires: list[str] = []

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


def modality_key(branch: Branch) -> str:
    """Return the dict key under which ``branch``'s features land in ``features_per_branch``.

    ``Branch.modality`` is the alias heads' ``attend_to`` lists target (e.g. ``"ground"``);
    when a branch leaves it at the empty default the registry name is the fallback. Every
    callsite that builds or queries ``features_per_branch`` uses this same resolution —
    keeping it as a one-line helper guards against drift between trainer / runner / head
    dispatch.
    """
    return branch.modality or branch.name


def resolve_owning_branch(head: QueryHead, branches: list[Branch]) -> Branch | None:
    """Pick the dispatch-owning branch for a head.

    Today (single-modality) returns the first branch whose ``modality`` (or ``name``
    fallback) appears in the head's ``attend_to`` list. Multi-modal heads will likely want
    an enriched return type (``list[Branch]``) once aerial / camera land — this function
    is the seam.

    Returns ``None`` when no branch matches; the caller is responsible for handling that
    (typically by skipping the post-stamp via :func:`core.element.stamp_source_branch_if_unset`).
    """
    by_modality = {modality_key(b): b for b in branches}
    for modality in getattr(head, "attend_to", []) or []:
        if modality in by_modality:
            return by_modality[modality]
    return None


def head_requires_branch_features(head) -> bool:
    """True iff ``head`` reads from ``features_per_branch`` at dispatch.

    Mirrors :attr:`QueryHead.requires_branch_features` with a duck-typed default of
    ``True`` for stub heads (test fixtures, legacy aerial heads) that don't declare it.
    Trainer / runner gate the branch backbone forward on
    ``any(head_requires_branch_features(h) for h in heads)`` — when no enabled head
    needs features, the backbone pass is skipped entirely.
    """
    return bool(getattr(head, "requires_branch_features", True))


def head_can_run(head, features_per_branch: dict) -> bool:
    """True iff ``head`` can be dispatched against the available ``features_per_branch``.

    Two ways a head qualifies: (a) it doesn't need branch features at all
    (:func:`head_requires_branch_features` is False — self-contained heads run
    unconditionally), or (b) at least one of its declared ``attend_to`` modalities is
    present in ``features_per_branch``.

    Used by every dispatch site (trainer's ``compute_batch_losses`` /
    ``_predict_one_sample``, runner's ``_dispatch_feature_centric``) so the gate stays
    consistent and a future head with ``requires_branch_features=False`` doesn't get
    silently dropped by the empty-modalities check.
    """
    if not head_requires_branch_features(head):
        return True
    if hasattr(head, "attended_modalities"):
        return bool(head.attended_modalities(features_per_branch))
    return any(m in features_per_branch for m in getattr(head, "attend_to", []) or [])


__all__ = [
    "Branch",
    "Head",
    "QueryHead",
    "head_can_run",
    "head_requires_branch_features",
    "modality_key",
    "resolve_owning_branch",
]
