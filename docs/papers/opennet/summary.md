# OpenNet — Incremental Learning for Autonomous Driving Object Detection with Balanced Loss

**Citation**: Yang et al., *OpenNet*, 2023 (arXiv:2311.14939). [PDF](paper.pdf) · [arXiv](https://arxiv.org/abs/2311.14939).

## Why this matters for the split-heads decision

Directly addresses the **per-class fine-tuning** justification for your split-head architecture. OpenNet's central problem statement: how do you add new classes to a deployed detection model without (a) retraining everything from scratch, (b) breaking old-class accuracy via catastrophic forgetting?

## The core problem (sec 1)

> "If the dataset of old classes is no longer available, directly fine-tuning a deployed model with new classes might bring about catastrophic forgetting in which information about past classes is quickly forgotten."

This is the active-learning workflow your codebase explicitly designs around: human reviewers correct/add labels for one class → those go back into per-head fine-tuning. If your detector is a unified-decoder model, fine-tuning on the new-class samples drifts the whole network's predictions on the old classes too.

## OpenNet's architecture choice (sec 3)

OpenNet replaces the standard ROI head with a **per-class-aware ROI head**:
- The shared backbone (Faster R-CNN style) is **frozen** during incremental learning.
- The classification sub-head's weights are split such that **each class has its own slice of the final linear layer**, and incremental learning only touches the slices for the new classes plus a "balance" regularizer for old ones.
- A **balanced loss** (Cross Entropy variant) compensates for the inevitable class imbalance at fine-tune time (you have N old-class samples in replay buffer, M new-class samples, M ≪ N).

This is **exactly the pattern your `PerClassClassifier` ([src/heads/_classifier.py](src/heads/_classifier.py)) implements** — per-class linear sub-modules with `freeze_all_except` for selective fine-tuning, plus the per-class checkpoint discipline (`<head>/<class>.pt`) that lets you ship a single class's update.

## Empirical results (sec 4)

OpenNet on KITTI with 4-base + 4-incremental classes:
- Vanilla Faster R-CNN fine-tuning: 28.7 mAP after incremental task → **catastrophic forgetting** on base classes.
- OpenNet's per-class-isolated fine-tuning: 51.2 mAP after incremental task → preserves base-class accuracy while learning new classes.

Same takeaway in the **continual-learning literature broadly**: per-class head isolation is the cleanest mechanism to support online learning without retraining.

## Counter-argument (where this doesn't apply)

If your fine-tuning workflow is "retrain the whole model on the union of old and new data every quarter", you don't need per-class isolation — you just train a unified-decoder model on the latest dataset snapshot. The per-class machinery is overhead.

The decision boils down to **deployment cadence**: per-class isolation makes sense when you need to ship a single-class fix in days, not quarters. If your operational reality is the latter, the unified-decoder approach has lower architectural overhead.

## Takeaway for this project

Cite this paper as the **active-learning justification** for your per-class classifier sub-modules in `marking_line` / `marking_polygon` heads. "Per-class output isolation enables incremental fine-tuning of one class without retraining the shared backbone, supporting the human-in-the-loop active learning loop described in [src/data/README.md](src/data/README.md). Inspired by OpenNet (Yang et al. 2023)."
