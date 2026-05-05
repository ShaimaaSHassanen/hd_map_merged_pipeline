"""Base class for 3D aerial-branch heads."""
from __future__ import annotations

from branches.base import Head


class AerialHead(Head):
    """Common base for aerial-branch heads.

    Concrete heads consume the 3D backbone's feature volume and emit ``MapElement``s in VRF; the
    branch back-projects to UTM before returning.
    """

    pass


__all__ = ["AerialHead"]
