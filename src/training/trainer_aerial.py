"""Aerial-branch (3D) trainer with optional knowledge distillation.

Two phases:
1. **Teacher**: train the model directly against GT (standard supervised loop).
2. **Student** (optional): train a fresh model against ``S_r = (S_g ∩ S_l) ∪ S_h`` produced by
   the teacher's predictions on the train split (THMA Eqs. 2-4). Reduces label-noise impact.

The teacher stage uses the standard ``BranchTrainer`` loop. Distillation is wired as a
``run_distillation_phase`` hook that owns the GT-refinement step. Model code is deferred — see
[branches/aerial/README.md](../branches/aerial/README.md).
"""
from __future__ import annotations

from typing import Literal

from training.trainer_base import BranchTrainer, TrainerConfig

AerialPhase = Literal["teacher", "distill"]


class AerialTrainer(BranchTrainer):
    """Trainer for the aerial (3D PC) branch."""

    def run_phase(self, phase: AerialPhase) -> None:
        if phase == "teacher":
            self.fit()
        elif phase == "distill":
            self.run_distillation_phase()
        else:
            raise ValueError(f"Unknown phase: {phase}")

    def run_distillation_phase(self) -> None:
        """Knowledge distillation — refine GT using a trained teacher's predictions, then train a student."""
        if self.config.dry_run:
            return
        raise NotImplementedError(
            "Knowledge distillation phase not implemented yet. See branches/aerial/README.md "
            "(\"Knowledge distillation\") for the plan."
        )


__all__ = ["AerialPhase", "AerialTrainer", "TrainerConfig"]
