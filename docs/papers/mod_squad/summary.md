# Mod-Squad — Designing Mixtures of Experts as Modular Multi-Task Learners

**Citation**: Chen, Shen, Ding, Luo, Yang, Liu (UMass / IBM / MIT-IBM Watson AI Lab), CVPR 2023 (arXiv:2212.08066). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2212.08066) · [Reference impl](https://github.com/UMass-Foundation-Model/Mod-Squad).

## Why this matters for the split-heads decision

Mod-Squad formalizes the cooperation-vs-specialization tension in multi-task learning — the exact tension underneath your "should I split heads or unify?" question. Their empirical answer: **modular per-task experts beat unified models on heterogeneous task suites**, but you need a routing mechanism to get the cooperation back.

## The framing (sec 3)

Two failure modes of multi-task learning:

1. **Negative transfer** (over-sharing): tasks with conflicting gradients pull a shared parameter in opposite directions. The unified model's weights settle in a compromise that's worse than per-task models.

2. **Wasted capacity** (over-specialization): tasks that DO share useful structure (e.g. lane lines and crosswalks both depend on edge features) are forced to learn it independently in fully-separate heads.

Their solution: **mixture-of-experts within each transformer layer**, with each task's queries routed to a sparse subset of experts. Tasks that share structure share experts; tasks that conflict get disjoint expert sets.

## The architecture (sec 4)

- **Shared backbone**: a transformer encoder. Task-agnostic.
- **MoE layers** at each transformer block: `K` experts per layer, top-`k` routing per token.
- **Per-task router heads**: each task has its own routing weights that decide which experts process its tokens.
- **Mutual-information loss**: encourages each expert to specialize (high MI between expert assignment and task identity), preventing the routing from collapsing to "every task uses every expert" (which would be a unified-decoder under a different name).

## Empirical results (sec 5)

On Taskonomy (13 dense vision tasks):
- Single-task baselines: independent models per task → 0% relative improvement (baseline).
- Vanilla MTL (shared encoder, per-task heads): -2.3% on average → **negative transfer**.
- Mod-Squad: **+5.1% on average** → cooperation + specialization both captured.

Two ablation findings that map directly onto your question:

1. **Removing the per-task routing** (forcing all tasks through the same experts) → -3.4% from full Mod-Squad. Specialization matters.
2. **Forcing each task into its own disjoint expert set** (no cooperation) → -2.7% from full. Pure-modular is also suboptimal.

The optimum is in the middle — modular by default with sharing where it helps.

## Connection to your codebase

Your current shape is closest to "vanilla MTL with per-task heads": one shared SegFormer encoder, per-element-type heads sharing a `QueryGeometryDecoder`. Mod-Squad's lesson: this is a reasonable starting point but **vulnerable to negative transfer** if you find that adding more heads (e.g. road_topology) hurts marking_line's F1.

The Mod-Squad upgrade path would be: replace the `QueryGeometryDecoder` with a small MoE — `K=4` decoder experts, each head's queries route to the top-2 — so curb-shaped queries can use polyline-specialist experts while polygon queries use polygon-specialist experts, without needing fully-disjoint decoders.

This is more sophisticated than what your project needs today. Mention it as a Phase 5+ (architecture-refactor) direction if F1 numbers plateau due to negative transfer.

## Takeaway for this project

Mod-Squad validates the **per-task / per-element-type head split** as the right starting point for a heterogeneous task suite. Its caveat: pure-modular (your current setup) leaves cooperation gains on the table. The sharing of `QueryGeometryDecoder` already captures some of that — you have a "1-expert" mini-MoE. If/when you scale to more element types and notice F1 stagnation, MoE-style routing is the principled next step before reaching for a unified decoder.
