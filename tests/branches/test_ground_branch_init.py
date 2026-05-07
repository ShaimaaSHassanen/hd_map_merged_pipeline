"""``GroundBranch.__init__`` — branch is a pure feature extractor (PR-5).

Heads live at top level (``configs/pipeline.yaml`` ``heads:`` block, trainer's
``top_level_components`` dict); the branch's ``__init__`` no longer accepts an
``enabled_heads`` kwarg. Pin that the constructor's surface is just backbone selection.
"""
from __future__ import annotations

import pytest

# SegFormer backbone is the heavy import; guard so the suite stays runnable without it.
pytest.importorskip("transformers")


def _make_branch(**kwargs):
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401  (registry side-effects)

    return GroundBranch(backbone_variant="MiT-B0", backbone_pretrained=False, **kwargs)


def test_ground_branch_default_construction_succeeds():
    """``GroundBranch()`` (no kwargs beyond backbone) constructs cleanly."""
    branch = _make_branch()
    assert branch.name == "ground_2_5d"
    assert branch.modality == "ground"


def test_ground_branch_does_not_accept_enabled_heads_kwarg():
    """``enabled_heads`` was removed in PR-5 — passing it raises ``TypeError``.

    Locks in the post-PR-5 surface: heads are top-level only. A regression that re-adds
    head ownership to the branch should fail this test.
    """
    with pytest.raises(TypeError):
        _make_branch(enabled_heads=["head:curb"])
