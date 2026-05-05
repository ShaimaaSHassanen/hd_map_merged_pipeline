---
description: Audit the roadmap against the current code state and recommend the next PR (delegates to the roadmap-tracker agent).
---

Use the `roadmap-tracker` agent to reconcile the roadmap checkboxes with the codebase and write a status report.

If $ARGUMENTS is empty, audit every phase. If $ARGUMENTS is a phase number (`0`..`9`) or a sub-folder path, scope the audit to that phase / sub-folder and pass it through to the agent.
