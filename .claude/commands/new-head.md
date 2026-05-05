---
description: Scaffold a new detection head end-to-end (delegates to the head-author agent).
---

Use the `head-author` agent to scaffold a new detection head for the HD Map Pipeline. The agent will ask you which branch (`2_5d` or `3d`), the head name, and the target element type, then create the head file, register it, add a config entry and threshold, write a test stub, and update the branch README.

If $ARGUMENTS contains hints (e.g. "3d crosswalk" or "2_5d arrow"), pass them through to the agent.
