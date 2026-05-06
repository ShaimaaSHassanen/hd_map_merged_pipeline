"""``GroundBranch.__init__`` post-PR-3c — ``enabled_heads`` is optional.

The runner-driven path constructs the branch with no heads (top-level heads live on the
runner). Pin that ``GroundBranch()`` and ``GroundBranch(enabled_heads=None)`` both succeed
and leave ``self.heads`` empty.

Trainer-driven construction (``enabled_heads=[...]``) is exercised by
``test_ground_branch_smoke.py`` — no need to repeat the head-attached path here.
"""
from __future__ import annotations

import pytest

# SegFormer backbone is the heavy import; guard so the suite stays runnable without it.
pytest.importorskip("transformers")


def _make_branch(**kwargs):
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401  (registry side-effects)

    return GroundBranch(backbone_variant="MiT-B0", backbone_pretrained=False, **kwargs)


def test_ground_branch_init_with_enabled_heads_none_succeeds_and_leaves_heads_empty():
    """``GroundBranch(enabled_heads=None)`` is the runner's calling convention.

    Heads live on the runner (top-level ``heads:`` in ``configs/pipeline.yaml``); the branch
    is constructed without any. The ``self.heads`` ``ModuleDict`` exists but is empty —
    trainer code that walks it (e.g. ``compute_loss_batch``) is a no-op for empty branches.
    """
    branch = _make_branch(enabled_heads=None)
    assert len(branch.heads) == 0


def test_ground_branch_init_with_no_enabled_heads_kwarg_succeeds():
    """Default ``GroundBranch()`` (kwarg omitted entirely) is equivalent to ``enabled_heads=None``."""
    branch = _make_branch()
    assert len(branch.heads) == 0


def test_ground_branch_init_with_empty_enabled_heads_list_succeeds():
    """``enabled_heads=[]`` is also a valid no-heads form (falsy guard inside ``__init__``)."""
    branch = _make_branch(enabled_heads=[])
    assert len(branch.heads) == 0
