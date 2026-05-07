"""``Augmenter`` ABC + config-driven factory.

Each augmenter takes a ``Sample`` and returns a (possibly modified) ``Sample``. The factory
:func:`build_augmenters_from_config` converts the YAML's ``augmentation`` block into a
list of augmenter instances.

YAML shape (per modality block):

```yaml
augmentation:
  bev:
    - { type: random_flip, axis: horizontal, p: 0.5 }
    - { type: color_jitter, brightness: 0.1, contrast: 0.1, p: 0.5 }
  # TODO(Phase 4): aerial: [...] and camera: [...] blocks land with those branches.
```

Augmenters are stateless w.r.t. samples (each ``__call__`` is a fresh stochastic draw) but
hold their parameters as instance attributes. Determinism for tests is achieved by passing
a per-augmenter ``rng`` kwarg.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from data.sample import Sample


class Augmenter(ABC):
    """Stateless-per-call sample → sample transform.

    Subclasses implement :meth:`__call__`. The contract:
    - Mutating the returned sample is allowed (callers expect it).
    - GT alignment must be preserved — if you flip the BEV, flip ``gt_elements`` too.
    - Sampling ``p`` is the augmenter's responsibility (each transform decides whether to
      fire on a given call). A ``p=1.0`` augmenter always fires.
    """

    name: str = ""

    @abstractmethod
    def __call__(self, sample: Sample, rng: np.random.Generator) -> Sample:
        """Apply the augmentation. ``rng`` is supplied by the caller for determinism."""


_TYPE_TO_CLASS_LAZY: dict[str, str] = {
    # Lazy registry — string keys map to ``module:class_name`` so the factory doesn't
    # import every augmenter at module-load time.
    "random_flip": "data.augmentations.random_flip:BEVRandomFlip",
    "color_jitter": "data.augmentations.color_jitter:BEVColorJitter",
}


def _resolve(type_name: str) -> type[Augmenter]:
    spec = _TYPE_TO_CLASS_LAZY.get(type_name)
    if spec is None:
        raise ValueError(
            f"unknown augmenter type {type_name!r}; valid: {sorted(_TYPE_TO_CLASS_LAZY)}"
        )
    module_path, cls_name = spec.split(":")
    module = __import__(module_path, fromlist=[cls_name])
    return getattr(module, cls_name)


def build_augmenters_from_config(spec: list[dict] | None) -> list[Augmenter]:
    """Build an ordered list of augmenters from the YAML's per-modality config block.

    ``spec`` is e.g. ``[{type: random_flip, axis: horizontal, p: 0.5}, ...]``. ``None`` /
    empty list returns ``[]`` (no-op augmentation chain). Unknown ``type`` raises
    ``ValueError`` with the valid options listed.
    """
    if not spec:
        return []
    out: list[Augmenter] = []
    for entry in spec:
        if "type" not in entry:
            raise ValueError(f"augmenter entry missing 'type' key: {entry!r}")
        kwargs = {k: v for k, v in entry.items() if k != "type"}
        AugmenterCls = _resolve(entry["type"])
        out.append(AugmenterCls(**kwargs))
    return out


__all__ = ["Augmenter", "build_augmenters_from_config"]
