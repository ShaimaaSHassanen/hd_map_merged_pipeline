# Multi-Task Learning for Dense Prediction Tasks: A Survey

**Citation**: Vandenhende, Georgoulis, Van Gansbeke, Proesmans, Dai, Van Gool (KU Leuven / ETH), IEEE TPAMI 2022 (arXiv:2004.13379). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2004.13379).

## Why this matters for the split-heads decision

The canonical reference for "shared encoder + task-specific heads" architectures in dense vision tasks. Maps directly onto your codebase's shape (one shared SegFormer encoder, multiple per-element-type heads).

## The taxonomy (sec 3-4)

The survey groups MTL architectures into two camps:

1. **Encoder-focused**: features shared as deep as possible; small task-specific decoders branching off late. Examples: Cross-Stitch, Sluice, NDDR-CNN, MTAN.
2. **Decoder-focused**: full per-task decoders, with cross-task interaction via distillation / attention modules at the decoder level. Examples: PAD-Net, MTI-Net, PAP-Net.

**Branched MTL networks** (sec 3.1.2) — "different groups of tasks branch out into their own sequence of layers, with the different branches gradually becoming more task-specific as they move to deeper layers" — is the exact pattern your codebase implements (shared backbone → branch features → per-element-type head taking shared features through its own queries + classifier sub-modules).

## When does split-head beat unified head?

The survey's empirical takeaways (sec 5):

- **Negative transfer** (one task's gradient harms another) is real and common — particularly when tasks have different output structure (e.g. polylines vs polygons, or dense semantic vs sparse instance).
- **Task balancing matters more than capacity sharing**. Per-task heads + per-task loss weights gives you fine-grained control; a unified head forces one set of weights to learn all imbalanced tasks at once.
- **Per-task heads are easier to fine-tune in isolation** — you can ship a per-head update without touching the shared encoder, exactly the active-learning workflow your codebase was designed for.

## When unified-head wins

- When tasks are highly related and benefit from each other's gradients (e.g. depth + normal estimation, semantic + instance segmentation).
- When inference latency budget is tight (one head pass vs N).
- When the task taxonomy is unstable (you keep adding/removing tasks); a unified head with class-conditional output adapts more cheaply.

## Concrete validation for your design

The survey explicitly endorses the **encoder-focused with per-task decoders** pattern (sec 3.1.1) for "tasks that are loosely related and require different output structures" — which is exactly your situation:
- `head:curb` outputs polylines.
- `head:marking_polygon` outputs polygons with permutation-equivariant matching.
- `head:road_topology` outputs relation edges.

These geometries have wildly different output structure. The survey would predict a unified-decoder approach (a la MapTRv2) gives mediocre per-task performance and a per-head approach (yours) gives better per-task numbers at the cost of a few % more compute. **MapTRv2's unified decoder works because all its outputs are point sequences** — same output structure across classes. Your road_topology head breaks that assumption.

## Takeaway for this project

The survey is the strongest single reference supporting your existing per-element-type split. Cite it as "we use an encoder-focused MTL architecture (Vandenhende et al. 2022) because our element types have heterogeneous output structures (polylines, polygons, relation edges) where unified-decoder approaches would force false sharing".
