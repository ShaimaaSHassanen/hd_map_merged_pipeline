"""Per-class binary classifier — head-local component for detect-then-classify heads.

Each class gets its own ``nn.Linear`` projection from the head's query-token dimension to
a single logit. Independence at the parameter level: no softmax coupling across classes,
adding a class registers a new linear sub-module, freezing all-except-one freezes every
other class's weights without touching the head's queries / cross-attention or the shared
geometry decoder.

The classifier is owned by the head (not the decoder) so the active-learning fine-tuning
flow can update a single class's weights without dragging the decoder along. See
:meth:`heads.QueryHead.freeze_all_except_class`.
"""
from __future__ import annotations

from typing import Iterator

import torch
from torch import nn


class PerClassClassifier(nn.Module):
    """Independent per-class binary classifiers operating on query tokens.

    Forward signature: ``(batch, num_queries, d_model) → dict[class_name, (batch, num_queries)]``.
    Each value is a pre-sigmoid logit; multiple classes can fire on the same query.
    """

    def __init__(self, d_model: int, class_names: list[str]) -> None:
        super().__init__()
        self.d_model = int(d_model)
        self.class_names = list(class_names)
        self._heads = nn.ModuleDict(
            {c: nn.Linear(self.d_model, 1) for c in self.class_names}
        )

    def forward(self, queries: torch.Tensor) -> dict[str, torch.Tensor]:
        return {c: head(queries).squeeze(-1) for c, head in self._heads.items()}

    def named_class_modules(self) -> Iterator[tuple[str, nn.Module]]:
        for c, head in self._heads.items():
            yield (c, head)

    def freeze_all_except(self, class_name: str) -> None:
        if class_name not in self._heads:
            raise KeyError(f"unknown class {class_name!r}; valid: {self.class_names}")
        for c, head in self._heads.items():
            for p in head.parameters():
                p.requires_grad = c == class_name


__all__ = ["PerClassClassifier"]
