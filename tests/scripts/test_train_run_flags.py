"""``scripts/train.py`` surfaces the per-run-layout flags (``--phase``, ``--run-name``, ``--no-resume``).

A ``--help`` smoke is the right cost / benefit for this: actually running training would
need a populated dataset + GPU, but losing one of these flags would silently strand the
caller on a default ``"current"`` phase. The grep pins them to the help output.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


_REPO_ROOT = Path(__file__).resolve().parents[2]
_TRAIN_SCRIPT = _REPO_ROOT / "scripts" / "train.py"


@pytest.mark.parametrize(
    "flag",
    ["--phase", "--run-name", "--resume-from", "--no-resume"],
)
def test_train_help_surfaces_run_layout_flag(flag):
    """Each documented per-run-layout flag must appear in ``--help``.

    Removing one would silently drop the CLI entry point for that knob — the trainer would
    then use whatever default the YAML carries and the user would have no way to override.
    """
    proc = subprocess.run(
        [sys.executable, str(_TRAIN_SCRIPT), "--help"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"--help exited {proc.returncode}; stderr={proc.stderr}"
    assert flag in proc.stdout, f"flag {flag!r} missing from --help; stdout={proc.stdout}"
