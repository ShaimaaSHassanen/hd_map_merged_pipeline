"""PyTorch collate function for ragged ``Sample`` batches.

Point clouds and voxel grids vary in length across samples, so we don't try to stack them. The
2.5D BEV branch stacks the BEV tensors normally; the 3D branch consumes the per-sample voxel
grids directly. ``gt_elements`` is left as a list-of-lists for the trainers to handle per-head.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import torch

from data.sample import Sample


def collate_samples(batch: Sequence[Sample]) -> dict:
    """Collate a list of ``Sample``s into a dict consumable by branch trainers.

    Returned keys:
    - ``samples``: the original list (for branches that prefer per-sample iteration)
    - ``bev_image``: tensor (B, 3, H, W) float32 in [0, 1]
    - ``has_gt``: bool — true iff every sample has GT (training); false otherwise (inference)
    """
    bev = np.stack([s.bev_image for s in batch], axis=0).astype(np.float32) / 255.0
    bev_t = torch.from_numpy(np.transpose(bev, (0, 3, 1, 2))).contiguous()
    return {
        "samples": list(batch),
        "bev_image": bev_t,
        "has_gt": all(s.has_gt for s in batch),
    }


__all__ = ["collate_samples"]
