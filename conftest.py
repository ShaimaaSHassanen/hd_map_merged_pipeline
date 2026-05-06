"""Add ``src/`` and ``tests/`` to ``sys.path`` so tests and shared fixtures resolve without
an install step.

Pytest discovers this file at the repo root and runs it before collecting tests. For non-test
entry points (CLI scripts, Docker), each ``scripts/*.py`` does its own 2-line bootstrap, and
production deployments set ``PYTHONPATH=/app/src`` in the Dockerfile.

``tests/`` is added so test modules can import shared scaffolding from ``_fixtures`` (e.g.
``from _fixtures import empty_pc, pose, y_junction_sample``) without turning ``tests/`` into a
formal package — keeping pytest discovery as plain test-file scanning.
"""
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent
for _dir in (_REPO_ROOT / "src", _REPO_ROOT / "tests"):
    if str(_dir) not in sys.path:
        sys.path.insert(0, str(_dir))
