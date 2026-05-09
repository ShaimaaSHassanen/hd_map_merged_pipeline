"""``scripts/evaluate.py`` surfaces the per-run-layout flags (``--phase``, ``--from-run``).

Regression test for the broken ckpt-resolution path: ``evaluate.py`` previously used a
removed ``trainer.ckpt_dir`` field. PR-N replaced that with the ``--phase`` / ``--from-run``
shape the other scripts (``run_inference.py``, ``train.py``) already use.

A ``--help`` grep is enough — running the script needs a config + dataset; losing either
flag from ``argparse`` would silently regress the CLI surface, which is what this test
catches.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


_REPO_ROOT = Path(__file__).resolve().parents[2]
_EVAL_SCRIPT = _REPO_ROOT / "scripts" / "evaluate.py"


@pytest.mark.parametrize("flag", ["--phase", "--from-run", "--ckpt-dir"])
def test_evaluate_help_surfaces_run_layout_flag(flag):
    """Each per-run-layout flag must appear in ``--help``.

    The pre-fix script silently used a ``trainer.ckpt_dir`` field that no longer exists;
    catching that today means failing if any of these CLI entry points goes missing.
    """
    proc = subprocess.run(
        [sys.executable, str(_EVAL_SCRIPT), "--help"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"--help exited {proc.returncode}; stderr={proc.stderr}"
    assert flag in proc.stdout, f"flag {flag!r} missing from --help; stdout={proc.stdout}"
