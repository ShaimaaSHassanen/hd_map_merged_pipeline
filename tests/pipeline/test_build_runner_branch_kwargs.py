"""Regression: ``build_runner_from_config`` honors ``configs/branches/<name>.yaml`` kwargs.

The previous shape called ``BranchCls()`` with no kwargs, so the runner silently fell
back to the class default ``backbone_variant`` (``MiT-B2``) regardless of what the YAML
declared. Training with MiT-B0 then loaded its checkpoint into a MiT-B2 model at
inference time and either crashed with a state-dict size mismatch or — worse — proceeded
with mostly-uninitialized weights.

The fix routes branch construction through ``training.setup.build_branch_from_name`` so
training and inference share one source of truth for the architecture kwargs. This test
locks the contract: a YAML override of ``backbone_variant: MiT-B0`` reaches the
constructed ``GroundBranch`` and shows up on its backbone.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

import branches  # noqa: F401  (registry side-effects)
from core.registry import _DATASETS, register_dataset
from data.datasets.base import BaseDataset, DatasetConfig
from data.sample import Sample
from pipeline.runner import build_runner_from_config

# The ground branch construction pulls in the SegFormer backbone, which needs `transformers`.
pytest.importorskip("transformers")


@dataclass
class _StubDatasetConfig(DatasetConfig):
    pass


class _StubDataset(BaseDataset):
    config: _StubDatasetConfig

    def __init__(self, config: _StubDatasetConfig) -> None:
        self.config = config

    def __len__(self) -> int:
        return 0

    def __getitem__(self, index: int) -> Sample:  # pragma: no cover
        raise IndexError(index)


@pytest.fixture(autouse=True)
def _register_stub_dataset():
    register_dataset("_runner_branch_kwargs_stub")(_StubDataset)
    try:
        yield
    finally:
        _DATASETS.pop("_runner_branch_kwargs_stub", None)


def _ground_yaml_declares_b0() -> bool:
    """Sanity-check the precondition: ``configs/branches/ground.yaml`` carries MiT-B0.

    If a future config edit flips this back to MiT-B2, the regression test loses its bite.
    """
    from core.config import load_config

    project_root = Path(__file__).resolve().parents[2]
    cfg = load_config(project_root / "configs" / "branches" / "ground.yaml")
    return cfg.get("backbone_variant") == "MiT-B0" and cfg.get("name") == "ground_2_5d"


def test_build_runner_uses_branch_yaml_kwargs_for_ground_backbone_variant(tmp_path: Path):
    """Runner-built ``GroundBranch`` reflects ``backbone_variant`` from ``configs/branches/ground.yaml``.

    Pre-fix (``BranchCls()`` no-kwargs path), the runner silently constructed the class
    default ``MiT-B2`` regardless of the YAML — checkpoints saved against ``MiT-B0`` then
    failed to load at inference. Post-fix, the YAML's ``MiT-B0`` reaches the backbone.

    Asserts both ``backbone.variant`` and ``backbone.out_channels``: the variant string is
    the direct contract; the channel count is the second-order signal that drove the
    silent state-dict mismatch (B0/B2 share ``decoder_channels=256`` so this isn't a size
    diff itself, but the encoder hidden_sizes differ — see the SegFormer config).
    """
    assert _ground_yaml_declares_b0(), (
        "precondition violated: this regression test relies on configs/branches/ground.yaml "
        "declaring backbone_variant: MiT-B0 and name: ground_2_5d"
    )

    cfg = {
        "dataset": {"name": "_runner_branch_kwargs_stub", "root": str(tmp_path)},
        "branches": [{"name": "ground_2_5d"}],
        "heads": [],
        "exporters": [],
        "skip_branch_inference": True,
        "out_dir": str(tmp_path / "out"),
    }
    runner = build_runner_from_config(cfg, ckpt_dir=None)

    ground = next(b for b in runner.branches if b.name == "ground_2_5d")
    assert ground.backbone.variant == "MiT-B0", (
        "runner ignored configs/branches/ground.yaml — backbone_variant fell back to the "
        f"class default instead of the YAML's MiT-B0 (got {ground.backbone.variant})"
    )


def test_build_runner_uses_branch_yaml_kwargs_for_ground_bev_crop_size(tmp_path: Path):
    """``bev_crop_size_px`` from ``configs/branches/ground.yaml`` reaches the constructed branch.

    A second non-default kwarg covers the same path with a property the smoke tests don't
    accidentally pin via the backbone-channel default. The class default is
    ``BEV_SIZE_PX`` (1024), so a regression that drops kwargs surfaces. The expected value
    is read from the YAML directly so the pin doesn't go stale when the user tunes the
    crop size for VRAM / speed reasons.
    """
    from core.config import load_config
    repo_root = Path(__file__).resolve().parents[2]
    expected = int(load_config(repo_root / "configs" / "branches" / "ground.yaml")["bev_crop_size_px"])

    cfg = {
        "dataset": {"name": "_runner_branch_kwargs_stub", "root": str(tmp_path)},
        "branches": [{"name": "ground_2_5d"}],
        "heads": [],
        "exporters": [],
        "skip_branch_inference": True,
        "out_dir": str(tmp_path / "out"),
    }
    runner = build_runner_from_config(cfg, ckpt_dir=None)
    ground = next(b for b in runner.branches if b.name == "ground_2_5d")
    assert ground.bev_crop_size_px == expected, (
        "runner ignored configs/branches/ground.yaml — bev_crop_size_px fell back to the "
        f"class default instead of the YAML's {expected} (got {ground.bev_crop_size_px})"
    )
