"""Decorator-based registries for branches, heads, datasets, and exporters.

Lets the runner build the pipeline from config (string names) without hard-coded class lookups.
Each new component imports `register_*` and decorates its class — the runner never imports the
component directly.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, TypeVar

T = TypeVar("T")

_BRANCHES: dict[str, type] = {}
_HEADS: dict[str, type] = {}
_DECODERS: dict[str, type] = {}
_DATASETS: dict[str, type] = {}
_EXPORTERS: dict[str, type] = {}


def _register_into(store: dict[str, type], kind: str) -> Callable[[str], Callable[[type[T]], type[T]]]:
    def decorator(name: str) -> Callable[[type[T]], type[T]]:
        if not name:
            raise ValueError(f"{kind} registration name must be non-empty")

        def wrap(cls: type[T]) -> type[T]:
            existing = store.get(name)
            if existing is not None and existing is not cls:
                raise ValueError(f"{kind} '{name}' already registered to {existing!r}")
            store[name] = cls
            return cls

        return wrap

    return decorator


register_branch = _register_into(_BRANCHES, "branch")
register_head = _register_into(_HEADS, "head")
register_decoder = _register_into(_DECODERS, "decoder")
register_dataset = _register_into(_DATASETS, "dataset")
register_exporter = _register_into(_EXPORTERS, "exporter")


class _Registry:
    """Read-side accessor; exposed as the singleton ``registry`` for runner / configs to consume."""

    @staticmethod
    def branches() -> dict[str, type]:
        return dict(_BRANCHES)

    @staticmethod
    def heads() -> dict[str, type]:
        return dict(_HEADS)

    @staticmethod
    def decoders() -> dict[str, type]:
        return dict(_DECODERS)

    @staticmethod
    def datasets() -> dict[str, type]:
        return dict(_DATASETS)

    @staticmethod
    def exporters() -> dict[str, type]:
        return dict(_EXPORTERS)

    @staticmethod
    def get_branch(name: str) -> type:
        return _lookup(_BRANCHES, name, "branch")

    @staticmethod
    def get_head(name: str) -> type:
        return _lookup(_HEADS, name, "head")

    @staticmethod
    def get_decoder(name: str) -> type:
        return _lookup(_DECODERS, name, "decoder")

    @staticmethod
    def get_dataset(name: str) -> type:
        return _lookup(_DATASETS, name, "dataset")

    @staticmethod
    def get_exporter(name: str) -> type:
        return _lookup(_EXPORTERS, name, "exporter")


def _lookup(store: dict[str, type], name: str, kind: str) -> type:
    cls = store.get(name)
    if cls is None:
        available = ", ".join(sorted(store)) or "<none registered>"
        raise KeyError(f"{kind} '{name}' is not registered. Available: {available}")
    return cls


registry = _Registry()


__all__ = [
    "register_branch",
    "register_dataset",
    "register_decoder",
    "register_exporter",
    "register_head",
    "registry",
]
