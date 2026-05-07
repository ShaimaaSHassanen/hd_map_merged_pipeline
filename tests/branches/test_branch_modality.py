"""``Branch.modality`` semantics — alias used to key ``features_per_branch``.

PR-3b adds ``Branch.modality: str = ""`` so heads can declare ``attend_to=["ground"]``
(the modality alias) independently of the registry name (``"ground_2_5d"``). PR-5 made the
trainer / runner the dispatch site — both build ``features_per_branch`` keyed by
``branch.modality`` (or ``branch.name`` fallback).
"""
from __future__ import annotations

from branches.base import Branch


def test_ground_branch_modality_is_ground():
    """Concrete pin: the production ``GroundBranch.modality`` is the ``"ground"`` alias."""
    from branches.ground.branch import GroundBranch
    assert GroundBranch.modality == "ground"
    # And it's distinct from the registry name — that's why the alias exists at all.
    assert GroundBranch.modality != GroundBranch.name


def test_aerial_branch_modality_is_aerial():
    """Concrete pin: the ``AerialBranch.modality`` alias is ``"aerial"`` (not the registry name)."""
    from branches.aerial.branch import AerialBranch
    assert AerialBranch.modality == "aerial"
    assert AerialBranch.modality != AerialBranch.name


def test_branch_base_class_modality_default_is_empty_string():
    """Sentinel: the ABC default is ``""``; subclasses must opt in to use the alias."""
    assert Branch.modality == ""
