"""``build_runner_from_config`` — YAML dict → constructed ``PipelineRunner``.

Pin the config-to-runner shape end-to-end without filesystem dependencies: register a stub
dataset class against the registry inside the test, point the YAML at it, and assert the
resulting runner has branches + top-level heads + exporters in the expected slots.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

import branches  # noqa: F401  (registry side-effects: branches + heads + exporters)
from core.registry import _DATASETS, register_dataset
from data.datasets.base import BaseDataset, DatasetConfig
from data.sample import Sample
from pipeline.runner import PipelineRunner, build_runner_from_config


@dataclass
class _StubDatasetConfig(DatasetConfig):
    """Inherits required fields from ``DatasetConfig`` so ``dataset_from_config`` builds it.

    ``root`` is the only required field and is always supplied by ``cfg`` in tests.
    """


class _StubDataset(BaseDataset):
    """Empty dataset registered just for the config-to-runner assembly test."""

    config: _StubDatasetConfig

    def __init__(self, config: _StubDatasetConfig) -> None:
        self.config = config
        self._poses = []

    def __len__(self) -> int:
        return 0

    def __getitem__(self, index: int) -> Sample:  # pragma: no cover
        raise IndexError(index)


@pytest.fixture(autouse=True)
def _register_stub_dataset():
    """Register the stub for the duration of the test, then yank it out of the registry.

    Avoids polluting the global registry across tests (and avoids a name collision if the
    test module is re-imported).
    """
    register_dataset("_test_stub_dataset")(_StubDataset)
    try:
        yield
    finally:
        _DATASETS.pop("_test_stub_dataset", None)


def _base_cfg(tmp_path: Path, *, branches_block: list[dict] | None = None, heads_block: list[str] | None = None) -> dict:
    """Build a minimal config dict.

    Defaults to the aerial branch + zero heads (the lightweight combo — no SegFormer download).
    The ground-branch variant is exercised in a separate test guarded by ``importorskip``.
    """
    return {
        "dataset": {
            "name": "_test_stub_dataset",
            "root": str(tmp_path),
        },
        "branches": branches_block if branches_block is not None else [{"name": "aerial_3d"}],
        "heads": heads_block if heads_block is not None else [],
        "exporters": ["lanelet2"],
        "confidence": {
            "default": 0.5,
            "thresholds": {"curb": 0.7},
        },
        "fusion": {"distance_threshold_m": 0.25},
        "out_dir": str(tmp_path / "out"),
        "skip_branch_inference": True,
    }


def test_build_runner_from_config_returns_pipeline_runner(tmp_path: Path):
    runner = build_runner_from_config(_base_cfg(tmp_path))
    assert isinstance(runner, PipelineRunner)


def test_build_runner_from_config_instantiates_top_level_heads_from_registry_keys(tmp_path: Path):
    """Heads listed at top level become instances on the runner — not on the branch.

    PR-3c moved heads out of ``branches[].enabled_heads`` and into a top-level ``heads:``
    section, keyed by ``head:<element_type>:<class>``. The runner stores the instances on
    ``runner.heads``; branches' own ``heads`` ``ModuleDict``s stay empty.

    Uses the aerial branch — instantiating ground would download SegFormer weights. The
    heads themselves are ``QueryHead``s with ``attend_to=['ground']``, which is fine: at
    construction time no dispatch happens, and the test asserts on ``runner.heads`` shape only.
    """
    cfg = _base_cfg(tmp_path, heads_block=["head:curb", "head:marking_line:detector"])
    runner = build_runner_from_config(cfg)

    head_names = {type(h).__name__ for h in runner.heads}
    assert head_names == {"CurbsHead", "MarkingLineDetectorHead"}


def test_build_runner_from_config_propagates_thresholds_and_fusion_distance(tmp_path: Path):
    """``confidence:`` + ``fusion:`` blocks land on ``runner.config`` after parsing."""
    runner = build_runner_from_config(_base_cfg(tmp_path))

    assert runner.config.thresholds.default == 0.5
    assert runner.config.thresholds.thresholds["curb"] == 0.7
    assert runner.config.fusion_distance_m == 0.25
    assert runner.config.skip_branch_inference is True


def test_build_runner_from_config_with_no_heads_section_yields_empty_heads_list(tmp_path: Path):
    """A YAML without ``heads:`` builds a runner with ``runner.heads == []`` → legacy fallback path.

    The runner's ``_run_one`` checks ``if self.heads`` and falls back to per-branch
    ``forward(sample)`` when empty. This is the contract that lets pre-PR-3c configs keep
    working until they're migrated.
    """
    cfg = _base_cfg(tmp_path)
    cfg.pop("heads")
    runner = build_runner_from_config(cfg)

    assert runner.heads == []


def test_build_runner_from_config_aerial_branch_constructs_with_no_heads(tmp_path: Path):
    """``AerialBranch`` constructed with no kwargs (heads live at top level now).

    PR-3c made every branch's ``enabled_heads`` optional; the factory just calls
    ``BranchCls()`` and the branch's own default plumbs through. ``AerialBranch.heads``
    is empty until Phase 4 migrates its heads to the new ``head:<element_type>:<class>`` form.
    """
    runner = build_runner_from_config(_base_cfg(tmp_path))

    aerial = next(b for b in runner.branches if b.name == "aerial_3d")
    assert len(aerial.heads) == 0


def test_build_runner_from_config_unknown_head_key_raises(tmp_path: Path):
    """A typo'd head key in YAML surfaces as a clear ``KeyError`` from the registry, not a
    silently-empty ``runner.heads``.
    """
    cfg = _base_cfg(tmp_path, heads_block=["head:nonexistent"])
    with pytest.raises(KeyError):
        build_runner_from_config(cfg)
