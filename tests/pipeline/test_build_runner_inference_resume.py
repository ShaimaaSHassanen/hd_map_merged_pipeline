"""``build_runner_from_config`` resolves checkpoints via the per-run layout.

Pin: with ``ckpt_dir`` unset and a ``runs_dir`` + ``phase`` carrying a checkpointed run, the
runner discovers ``<runs_dir>/<phase>/<run>/checkpoints/`` (via
:func:`training.runs.resolve_resume_checkpoint_dir`) and dispatches load_component for every
component it owns.

Synthetic shape: a registered stub dataset, an aerial branch (the only registered branch
that's CPU-cheap to instantiate without a SegFormer download), and a fake
``backbones/aerial_3d.pt`` written via the trainer's own checkpoint API. Post-build, the
runner's per-component "loaded backbones/aerial_3d.pt" log line must appear AND the resolved
ckpt dir must point at the seeded run — proof the resolver and the load both fired.

A second test pins the cold-start fallback: empty ``runs_dir`` → no resolved dir → cold-start
warning, but the runner still constructs cleanly.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pytest

import branches  # noqa: F401  (registry side-effects)
from core.registry import _DATASETS, register_dataset
from data.datasets.base import BaseDataset, DatasetConfig
from data.sample import Sample
from pipeline.runner import build_runner_from_config
from training.checkpoints import save_component
from training.runs import CHECKPOINTS_SUBDIR


@dataclass
class _StubDatasetConfig(DatasetConfig):
    pass


class _StubDataset(BaseDataset):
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
    register_dataset("_test_inference_resume_dataset")(_StubDataset)
    try:
        yield
    finally:
        _DATASETS.pop("_test_inference_resume_dataset", None)


def _seed_aerial_checkpoint(runs_dir: Path, phase: str, run_name: str) -> Path:
    """Save a sibling ``AerialBranch.backbone`` state into the per-run checkpoints dir.

    The aerial backbone is a placeholder ``nn.Module`` (no params yet) — we still get a
    valid ``.pt`` + ``.json`` pair on disk, which is what ``find_latest_run_with_checkpoints``
    keys on. The runner's per-component load then fires for ``backbones/aerial_3d``.
    """
    from branches.aerial.branch import AerialBranch

    seed_branch = AerialBranch()
    ckpt_dir = runs_dir / phase / run_name / CHECKPOINTS_SUBDIR
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    save_component(
        seed_branch.backbone,
        ckpt_dir,
        category="backbones",
        name=seed_branch.name,
        metadata={"step": 0, "epoch": 0},
    )
    return ckpt_dir


def _base_cfg(tmp_path: Path, *, runs_dir: Path, phase: str) -> dict:
    return {
        "dataset": {
            "name": "_test_inference_resume_dataset",
            "root": str(tmp_path),
        },
        "branches": [{"name": "aerial_3d"}],
        "heads": [],
        "exporters": [],
        "confidence": {"default": 0.5, "thresholds": {}},
        "fusion": {"distance_threshold_m": 0.25},
        "out_dir": str(tmp_path / "out"),
        "skip_branch_inference": True,
        "runs_dir": str(runs_dir),
        "phase": phase,
    }


def test_inference_resume_resolves_runs_phase_layout_and_logs_load(tmp_path, caplog):
    """``build_runner_from_config`` (no explicit ``ckpt_dir``) discovers the latest run with
    ``.pt`` files in the requested phase and dispatches the per-component load.

    Asserts on the runner-emitted log lines because the per-component log is the
    end-to-end signal that the resolver hit the right path AND ``load_component`` ran.
    """
    runs_dir = tmp_path / "runs"
    seeded_ckpt_dir = _seed_aerial_checkpoint(runs_dir, "phase_x", "run01")

    cfg = _base_cfg(tmp_path, runs_dir=runs_dir, phase="phase_x")

    caplog.set_level(logging.INFO, logger="pipeline.runner")
    build_runner_from_config(cfg)

    msgs = [r.getMessage() for r in caplog.records]
    # Resolver emits "inference loading checkpoints from <dir>" when it finds a run.
    discover_msgs = [m for m in msgs if "loading checkpoints from" in m and str(seeded_ckpt_dir) in m]
    assert discover_msgs, (
        f"expected 'inference loading checkpoints from {seeded_ckpt_dir}' log line; got {msgs}"
    )
    # Per-component load emits "loaded <category>/<name>.pt" for every loaded checkpoint.
    loaded_msgs = [m for m in msgs if "loaded backbones/aerial_3d.pt" in m]
    assert loaded_msgs, (
        f"expected 'loaded backbones/aerial_3d.pt' log line; got {msgs}"
    )


def test_inference_resume_falls_back_to_cold_start_when_no_runs(tmp_path, caplog):
    """Empty ``runs_dir`` → no resolved ckpt dir → cold-start warning; runner still builds.

    Pins the absence-of-checkpoints fallback so a missing prior run doesn't break startup.
    """
    runs_dir = tmp_path / "empty_runs"
    cfg = _base_cfg(tmp_path, runs_dir=runs_dir, phase="phase_x")

    caplog.set_level(logging.WARNING, logger="pipeline.runner")
    runner = build_runner_from_config(cfg)

    cold_msgs = [r.getMessage() for r in caplog.records if "cold-start" in r.getMessage().lower()]
    assert cold_msgs, (
        f"expected a cold-start warning when no runs exist; got {[r.getMessage() for r in caplog.records]}"
    )
    aerial = next(b for b in runner.branches if b.name == "aerial_3d")
    assert aerial is not None


def test_inference_resume_explicit_phase_arg_overrides_yaml(tmp_path, caplog):
    """Explicit ``phase=`` kwarg to ``build_runner_from_config`` wins over the YAML's ``phase``.

    Seeds two checkpointed phases and proves the kwarg drives the discovery.
    """
    runs_dir = tmp_path / "runs"
    yaml_phase_dir = _seed_aerial_checkpoint(runs_dir, "phase_yaml", "yaml_run")
    arg_phase_dir = _seed_aerial_checkpoint(runs_dir, "phase_arg", "arg_run")

    cfg = _base_cfg(tmp_path, runs_dir=runs_dir, phase="phase_yaml")
    caplog.set_level(logging.INFO, logger="pipeline.runner")
    build_runner_from_config(cfg, phase="phase_arg")

    msgs = [r.getMessage() for r in caplog.records]
    assert any(str(arg_phase_dir) in m for m in msgs), (
        f"expected discovery to point at phase_arg's run; got {msgs}"
    )
    assert not any(str(yaml_phase_dir) in m for m in msgs), (
        f"YAML phase must be ignored when explicit phase kwarg is supplied; got {msgs}"
    )
