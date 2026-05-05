"""ExporterBase — contract for all HD-map exporters."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterable

from core.element import MapElement


class ExporterBase(ABC):
    """Pure transform: ``list[MapElement]`` → format-specific file(s) on disk.

    Exporters never call back into the runner / branches — they receive a flat element list,
    optionally a config dict, and write to ``out_path``. Unsupported element types should be
    logged at WARNING level (don't crash).
    """

    name: str
    extension: str

    @abstractmethod
    def export(self, elements: Iterable[MapElement], out_path: Path) -> Path:
        """Write the export to ``out_path`` (single-file format) or to a directory at ``out_path``
        (bundle format). Returns the path actually written.
        """


__all__ = ["ExporterBase"]
