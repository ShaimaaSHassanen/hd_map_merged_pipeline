"""Per-head fine-tuner driven by review feedback (active learning loop).

Reads a per-head subset of the training DB (rows tagged with the matching head name) and runs a
short fine-tune of ONLY that head's parameters — backbone is frozen. Used after enough reviewed
samples have accumulated for a specific element type.
"""
from __future__ import annotations

from pathlib import Path

from branches.base import Branch
from training.trainer_base import TrainerConfig


class HeadFineTuner:
    """Fine-tune a single head from review-feedback samples."""

    def __init__(self, branch: Branch, head_name: str, training_db_path: Path, config: TrainerConfig) -> None:
        self.branch = branch
        self.head_name = head_name
        self.training_db_path = training_db_path
        self.config = config

    def fit(self) -> None:
        if self.config.dry_run:
            return
        # Real implementation:
        # 1) Build a tiny BaseDataset that yields Samples reconstructed from training-DB rows
        #    matching this head_name.
        # 2) Freeze backbone params; unfreeze only self.branch.heads[head_name].
        # 3) Reuse BranchTrainer-style loop with a small LR.
        raise NotImplementedError(
            "HeadFineTuner not implemented yet. See review/feedback.py for the training-DB schema."
        )


__all__ = ["HeadFineTuner"]
