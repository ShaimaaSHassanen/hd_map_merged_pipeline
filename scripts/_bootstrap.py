"""Add ``src/`` to ``sys.path`` for CLI scripts.

Each script in this directory imports ``_bootstrap`` first to keep the package layout flat (no
``pip install -e .``). In Docker, set ``PYTHONPATH=/app/src`` and skip this.
"""
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
