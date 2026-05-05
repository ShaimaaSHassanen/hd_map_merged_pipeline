"""Branch and Head abstract base classes.

Two reference branches subclass ``Branch``: the 2.5D BEV branch and the 3D point-cloud branch.
Both compose a backbone + multiple ``Head``s; each head emits a list of ``MapElement`` and
contributes a per-head loss term during training. The runner discovers branches and heads via
``core.registry`` — never imports them by class.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Iterable

import torch
from torch import nn

from core.element import MapElement
from core.element_types import ElementType
from data.sample import Sample


class Head(nn.Module, ABC):
    """Per-element-type detection head.

    Each head:
    - declares which ``ElementType``s it produces
    - consumes a feature map produced by the branch's backbone
    - emits ``list[MapElement]`` at inference time
    - returns a scalar loss at training time

    Heads must not import across branches. A 2.5D head may use anything from ``branches.2_5d`` and
    everything below ``branches.base``, but never from ``branches.3d``.
    """

    name: str
    output_element_types: tuple[ElementType, ...]

    def __init__(self) -> None:
        super().__init__()

    @abstractmethod
    def forward_inference(self, features: Any, sample: Sample) -> list[MapElement]:
        """Run inference. Returns the elements detected by this head for this sample."""

    @abstractmethod
    def compute_loss(self, features: Any, sample: Sample) -> torch.Tensor:
        """Compute the head's training loss against ``sample.gt_elements``.

        Should raise ``ValueError`` if ``sample.gt_elements is None``.
        """


class Branch(nn.Module, ABC):
    """A detection branch — backbone + multiple heads.

    The backbone runs once per sample; each enabled head consumes the resulting features. The
    runner calls ``forward(sample)`` at inference and ``compute_loss(sample)`` at training.
    """

    name: str

    def __init__(self, enabled_heads: Iterable[str]) -> None:
        super().__init__()
        self.enabled_heads: list[str] = list(enabled_heads)
        self.heads: nn.ModuleDict = nn.ModuleDict()

    def register_head(self, head: Head) -> None:
        """Attach a head to this branch. Heads not in ``enabled_heads`` are silently skipped."""
        if head.name not in self.enabled_heads:
            return
        self.heads[head.name] = head

    @abstractmethod
    def forward(self, sample: Sample) -> list[MapElement]:
        """Inference path: backbone → enabled heads → flat ``MapElement`` list."""

    @abstractmethod
    def compute_loss(self, sample: Sample) -> dict[str, torch.Tensor]:
        """Training path: per-head loss tensors keyed by head name (so trainers can weight them)."""

    @abstractmethod
    def load_weights(self, ckpt_dir: Path) -> None:
        """Load per-head checkpoints from ``<ckpt_dir>/<branch.name>/<head.name>.pt``."""

    def fine_tune_head(self, head_name: str, training_db: Any) -> None:
        """Active-learning hook: fine-tune one head from review-feedback samples in the training DB.

        Default implementation raises NotImplementedError — concrete branches can opt in.
        """
        raise NotImplementedError(f"{self.name} does not implement per-head fine-tuning yet")


__all__ = ["Branch", "Head"]
