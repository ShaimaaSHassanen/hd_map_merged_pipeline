---
description: Sync the configs/ tree with recent code changes — find dead keys, missing keys, broken includes (delegates to the config-keeper agent).
---

Use the `config-keeper` agent to scan recent changes and update the relevant configs.

If $ARGUMENTS is empty, default scope is "since the last commit on main". If $ARGUMENTS is a git ref, period (e.g. "1 week"), or path glob, pass it through to the agent as the scope hint.
