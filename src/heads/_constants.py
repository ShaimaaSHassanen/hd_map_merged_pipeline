"""Shared constants for ground-attending heads.

Single source of truth for the registry name + modality alias of the ground branch. Lives
in ``heads/_*`` (not in ``branches/ground/``) because re-exporting from a branch module
would create an import cycle: ``branches/ground/__init__.py`` imports head modules to trigger
registry side-effects, so head modules can't import back from there.
"""
from __future__ import annotations

GROUND_BRANCH = "ground_2_5d"
GROUND_MODALITY = "ground"


__all__ = ["GROUND_BRANCH", "GROUND_MODALITY"]
