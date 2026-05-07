"""Regression test: ``GroundBranch.backbone`` parameters must round-trip through
``save_component`` / ``load_component``.

This is the regression test demanded by CLAUDE.md convention 9 — the bug PR-4 fixed was that
the SegFormer backbone fine-tune was silently discarded under the legacy
``<ckpt_dir>/<branch>/<head>.pt`` layout: only heads were saved, the backbone wasn't, so a
resumed run reset to the HF-pretrained init and threw away every gradient step on the encoder.

The test stands a tiny SegFormer (MiT-B0, ``pretrained=False`` so no network call), perturbs
its parameters, saves the backbone via the categorized API, resets the parameters back to
zero, loads, and asserts every parameter is bit-exact equal to the perturbed snapshot.
"""
from __future__ import annotations

import pytest
import torch

from training.checkpoints import load_component, save_component


def _build_ground_branch():
    """Construct a ``GroundBranch`` with the smallest SegFormer variant (no HF download).

    ``pretrained=False`` skips the ``from_pretrained`` network call — the test only cares
    about save / load round-trip mechanics, not encoder quality.
    """
    pytest.importorskip("transformers")
    from branches.ground.branch import GroundBranch

    return GroundBranch(
        enabled_heads=[],
        backbone_variant="MiT-B0",
        bev_crop_size_px=64,
        backbone_pretrained=False,
    )


def test_backbone_roundtrip_preserves_every_parameter(tmp_path):
    """Save → reset → load → bit-exact match on every backbone parameter.

    Pre-PR-4 the backbone wasn't in ``branch.heads`` so the trainer's per-head save loop
    silently dropped its weights. PR-4 added ``Branch.named_components()`` yielding
    ``("backbones", branch.name, branch.backbone)`` so the trainer's iteration now picks it
    up. This test pins the round-trip behavior so a future refactor that loses the backbone
    again fails loudly.
    """
    branch = _build_ground_branch()

    # Perturb every parameter so the post-init state is distinguishable from the post-load state.
    with torch.no_grad():
        for p in branch.backbone.parameters():
            p.add_(torch.randn_like(p) * 0.05)

    snapshot = {n: p.detach().clone() for n, p in branch.backbone.named_parameters()}

    # Save under the canonical category/name pair the trainer uses.
    save_component(
        branch.backbone,
        tmp_path,
        category="backbones",
        name=branch.name,
        metadata={"step": 0, "epoch": 0},
    )
    assert (tmp_path / "backbones" / f"{branch.name}.pt").exists()
    assert (tmp_path / "backbones" / f"{branch.name}.json").exists()

    # Reset every parameter to zero so a no-op load can't accidentally pass.
    with torch.no_grad():
        for p in branch.backbone.parameters():
            p.zero_()
    for p in branch.backbone.parameters():
        assert torch.all(p == 0)

    loaded = load_component(branch.backbone, tmp_path, category="backbones", name=branch.name)
    assert loaded is True

    # Every parameter must match the pre-save snapshot bit-exact.
    for name, p in branch.backbone.named_parameters():
        assert torch.equal(p, snapshot[name]), f"backbone param {name!r} did not round-trip"
