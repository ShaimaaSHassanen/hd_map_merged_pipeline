"""Base class for 2.5D ground-branch heads."""
from __future__ import annotations

from typing import Any

import torch

from branches.base import Head


class GroundHead(Head):
    """Common base for ground-branch heads.

    Concrete heads consume the SegFormer feature pyramid and emit ``MapElement`` objects whose
    geometries are in UTM (after back-projecting from BEV pixel coordinates using the sample pose).
    """

    pass


__all__ = ["GroundHead"]
