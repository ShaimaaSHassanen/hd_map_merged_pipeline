---
description: Sync the section READMEs and CLAUDE.md with recent code changes (delegates to the doc-keeper agent).
---

Use the `doc-keeper` agent to scan recent changes and update the relevant READMEs.

If $ARGUMENTS is empty, default scope is "since the last commit on main". If $ARGUMENTS is a git ref, period (e.g. "1 week"), or path glob, pass it through to the agent as the scope hint.
