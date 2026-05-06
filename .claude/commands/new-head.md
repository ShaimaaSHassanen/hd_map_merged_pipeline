---
description: Scaffold a new detection head end-to-end (delegates to the head-author agent).
---

Use the `head-author` agent to scaffold a new detection head for the HD Map Pipeline. The agent will ask you which branch (`ground` / `ground_2_5d` for the 2.5D BEV branch, or `aerial` / `aerial_3d` for the 3D point-cloud branch), the head name, and the target element type, then create the head file, register it, add a config entry and threshold, write a test stub, and update the branch README.

If $ARGUMENTS contains hints (e.g. "aerial crosswalk" or "ground arrow"), pass them through to the agent. Note: for new ground markings, the project's convention is **detect-then-classify** — add the class to the existing `marking_line_classifier` / `marking_polygon_classifier` rather than scaffolding a new top-level head. The agent will surface this and confirm with you before scaffolding.
