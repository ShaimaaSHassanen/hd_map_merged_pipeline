"""Add ``src/`` to ``sys.path`` so tests and the package modules resolve without an install step.

Pytest discovers this file at the repo root and runs it before collecting tests. For non-test
entry points (CLI scripts, Docker), each ``scripts/*.py`` does its own 2-line bootstrap, and
production deployments set ``PYTHONPATH=/app/src`` in the Dockerfile.
"""
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
