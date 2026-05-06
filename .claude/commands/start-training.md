---
description: Start the training run for a roadmap phase whose implementation is complete, then fill in the baseline doc when done (delegates to the phase-trainer agent).
---

Use the `phase-trainer` agent to drive a phase's training stage end-to-end: print the exact commands, smoke-test, launch, monitor, run the evaluator, and fill in `docs/baselines/phase_<N>.md` with the achieved metrics.

If $ARGUMENTS is a phase number (`0`..`9`), train that phase. If $ARGUMENTS is empty, the agent picks the lowest-numbered phase whose implementation tasks are ✅ but whose training task is still ⬜/🟡.

If $ARGUMENTS is `--check`, the agent only prints the commands + readiness summary without launching anything.
