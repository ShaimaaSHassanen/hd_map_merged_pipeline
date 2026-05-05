"""Ground-branch (2.5D) trainer with phased schedule:

1. **MAE pre-training** — masked-patch reconstruction on unlabeled BEV crops.
2. **Weakly-supervised** — train on noisy single-trajectory labels.
3. **Supervised** — fine-tune on full multi-pass HD_Map labels.

The supervised stage uses the standard ``BranchTrainer`` loop. The first two stages are wired as
``run_mae_phase`` / ``run_weakly_supervised_phase`` hooks that subclasses or external scripts can
invoke independently. The model code that would actually do the forward pass is deferred — see
[branches/ground/README.md](../branches/ground/README.md).
"""
from __future__ import annotations

from typing import Literal

from training.trainer_base import BranchTrainer, TrainerConfig

GroundPhase = Literal["mae", "weakly_supervised", "supervised"]


class GroundTrainer(BranchTrainer):
    """Trainer for the ground (2.5D BEV) branch.

    Use ``run_phase("mae")`` / ``run_phase("weakly_supervised")`` / ``run_phase("supervised")``
    or call ``fit()`` directly to run the supervised stage only.
    """

    def run_phase(self, phase: GroundPhase) -> None:
        if phase == "mae":
            self.run_mae_phase()
        elif phase == "weakly_supervised":
            self.run_weakly_supervised_phase()
        elif phase == "supervised":
            self.fit()
        else:
            raise ValueError(f"Unknown phase: {phase}")

    def run_mae_phase(self) -> None:
        """Self-supervised MAE pre-training on unlabeled BEV crops."""
        if self.config.dry_run:
            return
        raise NotImplementedError(
            "MAE pre-training stage not implemented yet. See branches/ground/README.md "
            "(\"Pre-training schedule\") for the plan."
        )

    def run_weakly_supervised_phase(self) -> None:
        """Train on noisy single-trajectory BEV labels."""
        if self.config.dry_run:
            return
        raise NotImplementedError(
            "Weakly-supervised pre-training stage not implemented yet. See branches/ground/README.md."
        )


__all__ = ["GroundPhase", "GroundTrainer", "TrainerConfig"]
