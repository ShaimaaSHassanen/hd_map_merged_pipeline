"""``Branch.named_components`` + ``training.trainer_base.iter_trainable_components``.

Two tightly-coupled checkpoint-iteration entry points:

- ``Branch.named_components()`` yields the branch's owned components (today: backbone).
- ``iter_trainable_components(branch, top_level)`` yields the branch's components first,
  then the top-level dict's, in deterministic insertion order.

The trainer's ``_iter_components`` is a thin wrapper over the latter — covering the free
function covers both code paths.
"""
from __future__ import annotations

from torch import nn

from _fixtures import make_stub_branch
from training.trainer_base import iter_trainable_components


def test_stub_branch_without_backbone_yields_nothing():
    """``make_stub_branch`` doesn't set ``self.backbone`` — ``named_components`` yields ``[]``.

    The default impl on ``Branch`` does ``getattr(self, "backbone", None)`` and yields only
    when present. Stubs that lack a backbone must contribute zero components.
    """
    branch = make_stub_branch()
    assert list(branch.named_components()) == []


def test_branch_with_backbone_attribute_yields_backbones_category():
    """A branch with a ``backbone`` attribute yields ``("backbones", branch.name, backbone)``."""
    branch = make_stub_branch(name="ground_2_5d")
    fake_backbone = nn.Linear(2, 2)
    branch.backbone = fake_backbone

    triples = list(branch.named_components())
    assert triples == [("backbones", "ground_2_5d", fake_backbone)]


def test_iter_trainable_components_branch_first_then_top_level_in_order():
    """Branch components come first; top-level dict iterated in insertion order per category.

    The fix-point under test: inserting heads / fusion / decoders into ``top_level`` in some
    order and reading the resulting iteration must reproduce that exact (category, name)
    sequence after the branch's own components.
    """
    branch = make_stub_branch(name="ground_2_5d")
    branch.backbone = nn.Linear(2, 2)

    head_a = nn.Linear(1, 1)
    head_b = nn.Linear(1, 1)
    fusion_dedup = nn.Linear(1, 1)

    top_level = {
        "heads": {"curbs": head_a, "marking_line": head_b},
        "fusion": {"dedup": fusion_dedup},
    }
    out = list(iter_trainable_components(branch, top_level))
    expected = [
        ("backbones", "ground_2_5d", branch.backbone),
        ("heads", "curbs", head_a),
        ("heads", "marking_line", head_b),
        ("fusion", "dedup", fusion_dedup),
    ]
    assert out == expected


def test_iter_trainable_components_empty_top_level_only_yields_branch_components():
    """Empty top-level dict → just the branch's own ``named_components``."""
    branch = make_stub_branch()
    branch.backbone = nn.Linear(1, 1)
    triples = list(iter_trainable_components(branch, {}))
    assert [t[:2] for t in triples] == [("backbones", "stub")]
