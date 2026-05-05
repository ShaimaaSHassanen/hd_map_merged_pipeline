"""Normalize raw head outputs (logits, post-NMS scores) into [0, 1] confidence values."""
from __future__ import annotations

import math


def normalize_confidence(raw: float, head: str) -> float:
    """Map a raw head score to ``[0, 1]``.

    Default behavior: clamp to [0, 1] (assumes the head already emits a sigmoid-style score).
    Heads with non-standard score ranges should override by registering a per-head normalizer in
    ``configs/pipeline.yaml > confidence.scorer`` (TBD). For now, we treat everything as already
    normalized and clamp.
    """
    if math.isnan(raw):
        return 0.0
    return max(0.0, min(1.0, float(raw)))


__all__ = ["normalize_confidence"]
