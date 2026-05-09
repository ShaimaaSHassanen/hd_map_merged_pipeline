"""``training.setup`` branch-construction helpers — registry-name lookup + kwarg passthrough.

Three helpers, one source of truth for branch instantiation:

- ``resolve_branch_config_path(name)`` walks ``configs/branches/*.yaml`` and matches on
  the inner ``name:`` field (file stem can diverge from registry key —
  ``ground.yaml`` carries ``name: ground_2_5d``).
- ``build_branch_from_config_dict(cfg)`` strips non-kwarg keys (``name``, ``enabled_heads``)
  and forwards everything else to the registered branch class.
- ``build_branch_from_name(name)`` is the registry-name → instance shortcut both
  ``scripts/run_inference.py`` and ``pipeline.runner`` reach for.
"""
from __future__ import annotations

import pytest

import branches  # noqa: F401  (registry side-effects)
from training.setup import (
    build_branch_from_config_dict,
    resolve_branch_config_path,
)

# `transformers` is needed by the SegFormer backbone; the dict-builder test that
# instantiates ``GroundBranch`` is skipped in environments without it. The path-resolution
# tests don't need it (they only read YAML).
_TRANSFORMERS_AVAILABLE = True
try:  # pragma: no cover - environment probe
    import transformers  # noqa: F401
except ImportError:  # pragma: no cover
    _TRANSFORMERS_AVAILABLE = False


def test_resolve_branch_config_path_ground_returns_ground_yaml():
    """``ground_2_5d`` registry name resolves to ``configs/branches/ground.yaml``.

    File stem and registry name diverge here; the resolver must match on the inner
    ``name:`` field, not the filename stem.
    """
    path = resolve_branch_config_path("ground_2_5d")
    assert path.name == "ground.yaml"
    assert path.parent.name == "branches"


def test_resolve_branch_config_path_aerial_returns_aerial_yaml():
    """``aerial_3d`` → ``configs/branches/aerial.yaml`` — stem and registry name still differ."""
    path = resolve_branch_config_path("aerial_3d")
    assert path.name == "aerial.yaml"
    assert path.parent.name == "branches"


def test_resolve_branch_config_path_unknown_name_raises():
    """Bogus registry name surfaces a loud ``ValueError`` listing what was searched."""
    with pytest.raises(ValueError, match="no configs/branches/.*yaml carries name"):
        resolve_branch_config_path("not_a_real_branch_xyz")


@pytest.mark.skipif(not _TRANSFORMERS_AVAILABLE, reason="requires transformers")
def test_build_branch_from_config_dict_strips_name_and_enabled_heads():
    """``name`` and ``enabled_heads`` are dropped before kwargs reach ``BranchCls(**)``.

    ``GroundBranch.__init__`` doesn't accept ``enabled_heads`` — passing it through would
    raise ``TypeError: unexpected keyword argument``. The fact that this call succeeds is
    itself the assertion that the helper strips the key before the constructor is invoked.

    The remaining kwargs (``backbone_variant``, ``backbone_pretrained``, ``bev_crop_size_px``)
    are forwarded verbatim — verified by reading them back off the constructed instance.
    """
    cfg = {
        "name": "ground_2_5d",
        "enabled_heads": ["head:curb"],  # would TypeError if forwarded
        "backbone_variant": "MiT-B0",
        "backbone_pretrained": False,
        "bev_crop_size_px": 256,
    }
    branch = build_branch_from_config_dict(cfg)

    assert branch.name == "ground_2_5d"
    assert branch.backbone.variant == "MiT-B0"
    assert branch.bev_crop_size_px == 256


def test_build_branch_from_config_dict_aerial_no_extra_kwargs():
    """``AerialBranch`` takes no kwargs; the helper still strips ``name`` / ``enabled_heads``.

    The aerial branch is the lightweight smoke target — no SegFormer download, no
    ``transformers`` requirement — so it pins the strip-keys behavior even when the
    SegFormer-dependent ground variant is skipped.
    """
    cfg = {"name": "aerial_3d", "enabled_heads": []}
    branch = build_branch_from_config_dict(cfg)
    assert branch.name == "aerial_3d"


def test_build_branch_from_config_dict_unknown_kwarg_surfaces_typeerror():
    """A typo'd kwarg in ``configs/branches/<name>.yaml`` surfaces as ``TypeError``.

    Locks in the ``BranchCls(**kwargs)`` call shape — silently ignoring unknown kwargs
    would mask config typos and bring back the very class of bug this helper exists to
    prevent (training/inference architecture drift via a stale default).
    """
    cfg = {"name": "aerial_3d", "this_kwarg_does_not_exist": 42}
    with pytest.raises(TypeError):
        build_branch_from_config_dict(cfg)
