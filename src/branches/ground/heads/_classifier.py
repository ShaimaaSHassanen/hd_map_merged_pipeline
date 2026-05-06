"""Back-compat re-export shim — canonical home is now [src/heads/_classifier.py](../../../heads/_classifier.py).

PR-3a moved ``PerClassClassifier`` to the top-level ``src/heads/`` package as part of the
Phase 1 head-architecture refactor. Existing imports (``from branches.ground.heads._classifier
import PerClassClassifier``) still work via this shim. PR-3c retires this entire
``branches/ground/heads/`` directory.
"""
from heads._classifier import PerClassClassifier  # noqa: F401

__all__ = ["PerClassClassifier"]
