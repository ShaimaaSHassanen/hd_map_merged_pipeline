"""Module-level dispatch helpers in :mod:`branches.base`.

The trainer (``compute_batch_losses``, ``_predict_one_sample``) and the pipeline runner
(``_dispatch_feature_centric``) all gate the per-branch backbone forward and the per-head
dispatch on two helpers:

- :func:`head_requires_branch_features` — a duck-typed read of
  ``QueryHead.requires_branch_features`` with a default of ``True`` so legacy / stub heads
  (and aerial ``Head`` subclasses) keep their pre-flag semantics.
- :func:`head_can_run` — combines the above with ``QueryHead.attended_modalities`` so
  a self-contained head (``requires_branch_features=False``) runs unconditionally even
  with an empty ``features_per_branch``.

Pinning these here keeps the trainer + runner skip paths consistent with the helper
contract — drift between them silently re-introduces the redundant-backbone-forward bug
the flag was added to fix.
"""
from __future__ import annotations

from branches.base import (
    QueryHead,
    head_can_run,
    head_requires_branch_features,
)
from core.element_types import ElementType


class _BareHead:
    """Duck-typed stand-in with no ``requires_branch_features`` attribute."""

    name = "bare"
    attend_to: list[str] = ["ground"]


def test_head_requires_branch_features_default_true_for_duck_typed_head():
    """Heads (incl. legacy aerial ``Head`` subclasses, stubs) without the attribute default to True."""
    assert head_requires_branch_features(_BareHead()) is True


def test_head_requires_branch_features_reads_explicit_false():
    from _fixtures import make_stub_query_head

    head = make_stub_query_head(name="self_contained", requires_branch_features=False)
    assert head_requires_branch_features(head) is False


def test_head_requires_branch_features_reads_explicit_true():
    from _fixtures import make_stub_query_head

    head = make_stub_query_head(name="needs_feats", requires_branch_features=True)
    assert head_requires_branch_features(head) is True


def test_head_can_run_self_contained_head_with_empty_features_dict():
    """Self-contained head (``requires_branch_features=False``) runs even when no branch
    contributed features. This is the active gate that lets the trainer / runner skip the
    branch backbone forward entirely when only the unified-seg head is enabled.
    """
    from _fixtures import make_stub_query_head

    head = make_stub_query_head(name="self_contained", requires_branch_features=False)
    assert head_can_run(head, {}) is True


def test_head_can_run_self_contained_head_ignores_attend_to_modality_presence():
    """A self-contained head with ``attend_to=['camera']`` against a features dict that
    only has ``ground`` still runs — the modality gate is bypassed for self-contained heads.
    """
    from _fixtures import make_stub_query_head

    head = make_stub_query_head(
        name="self_contained_camera",
        requires_branch_features=False,
        attend_to=["camera"],
    )
    assert head_can_run(head, {"ground": object()}) is True


def test_head_can_run_feature_consuming_head_with_matching_modality_present():
    """Standard case: feature-consuming head with at least one ``attend_to`` modality
    present in ``features_per_branch`` runs.
    """
    from _fixtures import make_stub_query_head

    head = make_stub_query_head(name="ground_head", attend_to=["ground"])
    assert head_can_run(head, {"ground": object()}) is True


def test_head_can_run_feature_consuming_head_with_no_matching_modality_skipped():
    """Modality-dropout dispatch: a feature-consuming head whose ``attend_to`` modalities
    are all absent from ``features_per_branch`` is skipped (returns False).
    """
    from _fixtures import make_stub_query_head

    head = make_stub_query_head(name="aerial_only", attend_to=["aerial"])
    assert head_can_run(head, {"ground": object()}) is False
    assert head_can_run(head, {}) is False


def test_head_can_run_duck_typed_head_falls_back_to_attend_to_intersection():
    """A duck-typed head without ``attended_modalities`` still gets the modality-intersection
    gate from ``head_can_run`` so legacy aerial heads keep the same skip semantics.
    """
    head = _BareHead()
    assert head_can_run(head, {"ground": object()}) is True
    assert head_can_run(head, {"aerial": object()}) is False


def test_head_requires_branch_features_class_default_on_querys_head_subclass():
    """``QueryHead.requires_branch_features = True`` by class default — concrete subclasses
    that don't set the attribute inherit the True default.
    """
    import torch
    from torch import nn

    class _Concrete(QueryHead):
        name = "concrete"
        output_element_types = (ElementType.CURB,)

        def __init__(self) -> None:
            super().__init__()
            self._param = nn.Parameter(torch.zeros(1))

        def forward_inference(self, features_per_branch, sample):  # pragma: no cover
            return []

        def compute_loss(self, features_per_branch, sample):  # pragma: no cover
            return torch.zeros(())

    head = _Concrete()
    assert head.requires_branch_features is True
    assert head_requires_branch_features(head) is True


__all__: list[str] = []
