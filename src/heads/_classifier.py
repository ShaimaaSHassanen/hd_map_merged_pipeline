"""Per-class binary classifier shared by ``marking_line_classifier`` and
``marking_polygon_classifier``.

Each registered class is its own ``nn.Conv2d(in_channels, 1, kernel_size=1) → sigmoid``. Weights
are independent — there is **no softmax coupling** across classes. This is the load-bearing
invariant of the detect-then-classify architecture: adding a new class registers a new
sub-module, fine-tuning that class only adjusts its own weights, and existing classes' weights
are unchanged.

A single ``PerClassClassifier`` instance serves a whole "classifier head" — it manages a
``nn.ModuleDict`` of one binary head per class.

This is the canonical home post-PR-3a. ``branches/ground/heads/_classifier.py`` re-exports
from here for back-compat until PR-3c retires the legacy directory.
"""
from __future__ import annotations

import torch
from torch import nn


class PerClassClassifier(nn.Module):
    """An independent-weights binary classifier per class.

    Output of ``forward`` is a dict ``{class_name: tensor(B, 1, H, W)}`` of pre-sigmoid logits.
    Apply ``torch.sigmoid`` at consumption time so callers can choose between BCEWithLogitsLoss
    (training) and explicit sigmoids (inference).
    """

    def __init__(self, in_channels: int, class_names: list[str]) -> None:
        super().__init__()
        if not class_names:
            raise ValueError("PerClassClassifier requires at least one class name")
        self.in_channels = in_channels
        self._heads = nn.ModuleDict({name: nn.Conv2d(in_channels, 1, kernel_size=1) for name in class_names})

    @property
    def class_names(self) -> list[str]:
        return list(self._heads.keys())

    def named_class_modules(self):
        """Yield ``(class_name, conv_module)`` pairs — independently-trainable per-class weights.

        Used by the trainer's per-class checkpoint layout: each class is its own
        ``nn.Conv2d`` and lands in ``<ckpt_dir>/heads/<head_name>/<class_name>.pt`` so
        Phase 7's active-learning loop can ship a single-class update.
        """
        return iter(self._heads.items())

    def add_class(self, name: str) -> None:
        """Register a new per-class head with freshly-initialized weights.

        Existing classes' weights are untouched. After calling this, fine-tune by freezing
        everything except ``self._heads[name].parameters()``.
        """
        if name in self._heads:
            raise ValueError(f"class {name!r} already registered")
        self._heads[name] = nn.Conv2d(self.in_channels, 1, kernel_size=1)

    def freeze_class(self, name: str) -> None:
        for p in self._heads[name].parameters():
            p.requires_grad = False

    def unfreeze_class(self, name: str) -> None:
        for p in self._heads[name].parameters():
            p.requires_grad = True

    def freeze_all_except(self, name: str) -> None:
        """Freeze every class head except ``name`` — used during per-class fine-tune."""
        for cls_name, head in self._heads.items():
            for p in head.parameters():
                p.requires_grad = cls_name == name

    def forward(self, features: torch.Tensor) -> dict[str, torch.Tensor]:
        return {name: head(features) for name, head in self._heads.items()}


__all__ = ["PerClassClassifier"]
