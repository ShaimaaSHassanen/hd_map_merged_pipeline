"""``branches.base.modality_key`` — alias / name fallback rule.

PR-5 made the helper the single resolution point for ``features_per_branch`` keys: the
trainer's ``_features_per_branch_batch`` and the pipeline runner's per-sample dispatch
both call it. Pin the two-branch behavior here so a future edit can't silently flip the
fallback (e.g. returning ``""`` or ``None`` instead of the registry name) and break
``QueryHead.attend_to`` lookups across the codebase.
"""
from __future__ import annotations

from _fixtures import make_stub_branch
from branches.base import modality_key


def test_empty_modality_falls_back_to_branch_name():
    """``modality=""`` (the ``Branch`` ABC default) → registry ``name`` is the key."""
    branch = make_stub_branch(name="ground_2_5d", modality="")
    assert modality_key(branch) == "ground_2_5d"


def test_explicit_modality_wins_over_name():
    """A non-empty ``modality`` is the alias heads' ``attend_to`` lists target."""
    branch = make_stub_branch(name="ground_2_5d", modality="ground")
    assert modality_key(branch) == "ground"
