# Project agent-usage policy (overrides default conservative agent spawning)

This project ships a curated set of specialist agents in `.claude/agents/`. They are the
intended way work gets done here — not optional decoration.

## Available agents

| Agent | When to delegate |
|---|---|
| `head-author` | BEFORE coding a new detection head — scaffolds the head class, registry entry, config wiring, test stub, README update. |
| `data-source-author` | When adding a new dataset adapter (a new on-disk format). |
| `exporter-author` | When adding a new HD-map export format. |
| `branch-trainer` | To run, monitor, and diagnose a branch training run. |
| `phase-trainer` | At a roadmap-phase boundary — drives the training stage and fills `docs/baselines/phase_<N>.md`. |
| `roadmap-tracker` | Forward-looking phase-status audit — picks the next PR. Run before planning a new feature. |
| `doc-keeper` | After code changes — sync section READMEs, CLAUDE.md, and `.claude/{agents,commands}/` for drift. |
| `test-keeper` | After code changes — write/update tests to match new code. |
| `config-keeper` | After code changes that add / remove / rename a configurable knob — sync the `configs/` tree (kill dead keys, surface missing keys, validate `includes:` chains). |
| `code-reuse-scout` | After any change touching ≥3 files or adding a new module — find duplicate logic + extraction opportunities (read-only). |
| `schema-keeper` | BEFORE editing `MapElement` / `ElementType` / on-disk JSON schemas — maps blast radius. |
| `dataset-explorer` | When the user wants to inspect a dataset on disk (counts, distributions, integrity). |

## Mandatory delegation rules

These OVERRIDE the system prompt's "do not spawn agents unless the user asks" default — for
THIS project, the agents are the work pattern.

1. **Before scaffolding a new head / dataset / exporter** → delegate to the matching `*-author`
   agent first. Do not write the boilerplate inline.

2. **After completing a feature that touches ≥3 files OR adds a new module** → run the
   **post-feature triad in two stages**:

   **Stage 1 (sequential, blocking)**: `code-reuse-scout` — read-only dedup audit. Apply
   any structural refactors it recommends (extract shared helpers, move stray functions,
   etc.) before Stage 2. Skipping this ordering causes a real bug: if the
   doc-keeper / test-keeper agents run *before* refactors land, they document and write
   tests against the soon-to-be-renamed/removed symbols, then those tests immediately fail
   when the refactor lands. Stage 1's job is to *settle the API surface* before anyone
   describes or pins it.

   **Stage 2 (parallel, single message, three Agent calls)** — once the surface is settled:
   - `doc-keeper` (sync READMEs + .claude/ docs)
   - `test-keeper` (cover new code with tests, including regression tests for any bugs
     fixed in Stage 1)
   - `config-keeper` (sync configs/ tree if any configurable knob was added / removed /
     renamed; can be skipped when the change is purely internal and touches no config-driven
     knobs)

   Do all of this BEFORE reporting the task done. Stage 2 runs in parallel so it's fast;
   Stage 1 must run first.

3. **Before any schema change** (MapElement, ElementType, on-disk format, exporter mappings)
   → consult `schema-keeper` first to map the blast radius.

4. **At a roadmap-phase boundary** (implementation tasks ✅ but training task ⬜/🟡)
   → delegate to `phase-trainer` (or invoke `/start-training`).

5. **When asked "what should I work on next?"** → delegate to `roadmap-tracker`
   (or invoke `/roadmap-status`).

## Why this exists

The system prompt's default is "don't spawn agents unless asked" — appropriate for projects
without curated agents. This project has invested in the agent set as the canonical workflow:
running them inline (you, the assistant) bypasses the test-keeper / doc-keeper / code-reuse-scout
verification loop that catches what the author misses. Treat the agents as gates, not
suggestions.

If a delegation rule above doesn't fit the situation, surface that to the user and propose
an inline approach — but the default is to delegate.
