"""``training.runs`` — per-run directory layout + resume resolver.

Pins the public contract of :mod:`training.runs`:

- ``default_run_name`` returns a 15-char UTC timestamp; deterministic given ``when``.
- ``resolve_run_dir`` materializes the ``<runs_root>/<phase>/<run_name>/{tb, checkpoints}/``
  layout; honors explicit and default run names; ``create=False`` skips mkdir; rejects
  empty phase.
- ``find_latest_run_with_checkpoints`` picks the most-recently-modified run with at least
  one ``.pt`` under its ``checkpoints/``; supports ``exclude``; returns ``None`` when the
  phase dir doesn't exist.
- ``find_run`` resolves a named run or raises ``FileNotFoundError``.
- ``resolve_resume_run`` / ``resolve_resume_checkpoint_dir`` dispatch ``"latest"`` /
  ``"none"`` (and synonyms) / explicit-name to the corresponding resolver and (for the
  checkpoint variant) append :data:`CHECKPOINTS_SUBDIR`.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from training.runs import (
    CHECKPOINTS_SUBDIR,
    TB_SUBDIR,
    default_run_name,
    find_latest_run_with_checkpoints,
    find_run,
    resolve_resume_checkpoint_dir,
    resolve_resume_run,
    resolve_run_dir,
)


def test_default_run_name_returns_15_char_iso8601_timestamp():
    name = default_run_name()
    assert len(name) == 15
    assert name[8] == "T"
    # Round-trips back through ``strptime`` — proves it's a real ``%Y%m%dT%H%M%S``.
    datetime.strptime(name, "%Y%m%dT%H%M%S")


def test_default_run_name_is_deterministic_for_a_fixed_instant():
    fixed = datetime(2026, 5, 9, 18, 45, 30, tzinfo=timezone.utc)
    assert default_run_name(when=fixed) == "20260509T184530"
    assert default_run_name(when=fixed) == default_run_name(when=fixed)


def test_default_run_name_advances_when_clock_advances():
    earlier = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    later = earlier + timedelta(seconds=1)
    assert default_run_name(when=earlier) != default_run_name(when=later)


def test_resolve_run_dir_creates_tb_and_checkpoints_subdirs(tmp_path):
    run_dir = resolve_run_dir(tmp_path, "phase_a", "run01")
    assert run_dir == tmp_path / "phase_a" / "run01"
    assert (run_dir / TB_SUBDIR).is_dir()
    assert (run_dir / CHECKPOINTS_SUBDIR).is_dir()


def test_resolve_run_dir_default_run_name_is_iso8601_timestamp(tmp_path):
    run_dir = resolve_run_dir(tmp_path, "phase_a")
    assert run_dir.parent == tmp_path / "phase_a"
    # Default run name must parse as the documented timestamp.
    datetime.strptime(run_dir.name, "%Y%m%dT%H%M%S")
    assert (run_dir / TB_SUBDIR).is_dir()
    assert (run_dir / CHECKPOINTS_SUBDIR).is_dir()


def test_resolve_run_dir_create_false_does_not_touch_filesystem(tmp_path):
    run_dir = resolve_run_dir(tmp_path, "phase_a", "lookup_only", create=False)
    assert run_dir == tmp_path / "phase_a" / "lookup_only"
    assert not run_dir.exists()
    assert not (tmp_path / "phase_a").exists()


def test_resolve_run_dir_empty_phase_raises_value_error(tmp_path):
    with pytest.raises(ValueError, match="phase"):
        resolve_run_dir(tmp_path, "", "run01")


def _seed_run_with_checkpoint(runs_root: Path, phase: str, run_name: str, *, with_pt: bool) -> Path:
    """Build ``runs_root/phase/run_name/checkpoints/`` and optionally drop a ``.pt`` in it."""
    run = runs_root / phase / run_name
    (run / CHECKPOINTS_SUBDIR).mkdir(parents=True, exist_ok=True)
    if with_pt:
        (run / CHECKPOINTS_SUBDIR / "stub.pt").write_bytes(b"x")
    return run


def test_find_latest_run_with_checkpoints_skips_runs_without_pt(tmp_path):
    """Three runs: only the one with a ``.pt`` is selectable."""
    _seed_run_with_checkpoint(tmp_path, "phase_a", "no_ckpt_a", with_pt=False)
    has = _seed_run_with_checkpoint(tmp_path, "phase_a", "has_ckpt", with_pt=True)
    _seed_run_with_checkpoint(tmp_path, "phase_a", "no_ckpt_b", with_pt=False)

    found = find_latest_run_with_checkpoints(tmp_path, "phase_a")
    assert found is not None
    assert found.resolve() == has.resolve()


def test_find_latest_run_with_checkpoints_picks_newest_mtime_when_multiple_match(tmp_path):
    """Multiple checkpointed runs → the one with the newest mtime wins."""
    older = _seed_run_with_checkpoint(tmp_path, "phase_a", "older", with_pt=True)
    newer = _seed_run_with_checkpoint(tmp_path, "phase_a", "newer", with_pt=True)
    # Backdate ``older`` so ``newer.stat().st_mtime`` is strictly larger.
    past = time.time() - 60.0
    os.utime(older, (past, past))

    found = find_latest_run_with_checkpoints(tmp_path, "phase_a")
    assert found is not None
    assert found.resolve() == newer.resolve()


def test_find_latest_run_with_checkpoints_exclude_skips_target(tmp_path):
    """``exclude`` skips the named run even when it would otherwise win."""
    older = _seed_run_with_checkpoint(tmp_path, "phase_a", "older", with_pt=True)
    newer = _seed_run_with_checkpoint(tmp_path, "phase_a", "newer", with_pt=True)
    past = time.time() - 60.0
    os.utime(older, (past, past))

    # Without exclude → newer wins. With ``exclude=newer`` → older wins.
    assert find_latest_run_with_checkpoints(tmp_path, "phase_a", exclude=newer).resolve() == older.resolve()


def test_find_latest_run_with_checkpoints_returns_none_when_phase_dir_missing(tmp_path):
    assert find_latest_run_with_checkpoints(tmp_path, "phase_does_not_exist") is None


def test_find_latest_run_with_checkpoints_returns_none_when_no_runs_have_pt(tmp_path):
    _seed_run_with_checkpoint(tmp_path, "phase_a", "empty_a", with_pt=False)
    _seed_run_with_checkpoint(tmp_path, "phase_a", "empty_b", with_pt=False)
    assert find_latest_run_with_checkpoints(tmp_path, "phase_a") is None


def test_find_run_returns_existing_dir(tmp_path):
    seeded = _seed_run_with_checkpoint(tmp_path, "phase_a", "specific", with_pt=False)
    found = find_run(tmp_path, "phase_a", "specific")
    assert found.resolve() == seeded.resolve()


def test_find_run_missing_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="no run found"):
        find_run(tmp_path, "phase_a", "nope")


def test_resolve_resume_run_latest_dispatches_to_finder(tmp_path):
    target = _seed_run_with_checkpoint(tmp_path, "phase_a", "winner", with_pt=True)
    resolved = resolve_resume_run(tmp_path, "phase_a", "latest")
    assert resolved is not None
    assert resolved.resolve() == target.resolve()


@pytest.mark.parametrize("token", ["none", "", "off", "false", "NONE", "  None  "])
def test_resolve_resume_run_disable_tokens_return_none(tmp_path, token):
    """Documented disable tokens (case-insensitive, whitespace-trimmed) → ``None``."""
    # Seed a checkpointed run so any accidental ``"latest"`` fallback would resolve to it.
    _seed_run_with_checkpoint(tmp_path, "phase_a", "would_be_latest", with_pt=True)
    assert resolve_resume_run(tmp_path, "phase_a", token) is None


def test_resolve_resume_run_explicit_name_dispatches_to_find_run(tmp_path):
    target = _seed_run_with_checkpoint(tmp_path, "phase_a", "specific", with_pt=False)
    resolved = resolve_resume_run(tmp_path, "phase_a", "specific")
    assert resolved is not None
    assert resolved.resolve() == target.resolve()


def test_resolve_resume_run_explicit_unknown_name_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        resolve_resume_run(tmp_path, "phase_a", "missing_run")


def test_resolve_resume_run_exclude_passed_through_to_finder(tmp_path):
    """``exclude`` for the ``"latest"`` token must reach the finder."""
    older = _seed_run_with_checkpoint(tmp_path, "phase_a", "older", with_pt=True)
    newer = _seed_run_with_checkpoint(tmp_path, "phase_a", "newer", with_pt=True)
    past = time.time() - 60.0
    os.utime(older, (past, past))

    resolved = resolve_resume_run(tmp_path, "phase_a", "latest", exclude=newer)
    assert resolved is not None
    assert resolved.resolve() == older.resolve()


def test_resolve_resume_checkpoint_dir_appends_checkpoints_subdir(tmp_path):
    target = _seed_run_with_checkpoint(tmp_path, "phase_a", "winner", with_pt=True)
    resolved = resolve_resume_checkpoint_dir(tmp_path, "phase_a", "latest")
    assert resolved is not None
    assert resolved == target / CHECKPOINTS_SUBDIR
    assert resolved.is_dir()


def test_resolve_resume_checkpoint_dir_explicit_name_appends_subdir(tmp_path):
    target = _seed_run_with_checkpoint(tmp_path, "phase_a", "specific", with_pt=False)
    resolved = resolve_resume_checkpoint_dir(tmp_path, "phase_a", "specific")
    assert resolved == target / CHECKPOINTS_SUBDIR


def test_resolve_resume_checkpoint_dir_disable_token_returns_none(tmp_path):
    _seed_run_with_checkpoint(tmp_path, "phase_a", "would_be_latest", with_pt=True)
    assert resolve_resume_checkpoint_dir(tmp_path, "phase_a", "none") is None


def test_resolve_resume_checkpoint_dir_no_prior_runs_returns_none(tmp_path):
    assert resolve_resume_checkpoint_dir(tmp_path, "fresh_phase", "latest") is None
