"""PyTorch collate function for ragged ``Sample`` batches + shared BEV-to-tensor helper.

Point clouds and voxel grids vary in length across samples, so we don't try to stack them. The
2.5D BEV branch stacks the BEV tensors normally; the 3D branch consumes the per-sample voxel
grids directly. ``gt_elements`` is left as a list-of-lists for the trainers to handle per-head.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import torch

from data.sample import Sample


def bev_to_tensor(bev_image: np.ndarray, device: torch.device | None = None) -> torch.Tensor:
    """``(H, W, 3) uint8`` → ``(1, 3, H, W) float32`` in [0, 1].

    The single-sample inverse of the batched BEV stack inside ``collate_samples`` — both must
    apply the same dtype conversion + transpose so single-sample inference and batched
    training don't silently drift.
    """
    arr = np.ascontiguousarray(bev_image).astype(np.float32) / 255.0
    t = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).contiguous()
    return t if device is None else t.to(device)


def module_device(module: torch.nn.Module) -> torch.device:
    """The device of the module's first parameter, or CPU if the module has none."""
    try:
        return next(module.parameters()).device
    except StopIteration:
        return torch.device("cpu")


def collate_samples(batch: Sequence[Sample]) -> dict:
    """Collate a list of ``Sample``s into a dict consumable by branch trainers.

    Returned keys:
    - ``samples``: the original list (for branches that prefer per-sample iteration)
    - ``bev_image``: tensor (B, 3, H, W) float32 in [0, 1]
    - ``has_gt``: bool — true iff every sample has GT (training); false otherwise (inference)
    """
    bev = torch.cat([bev_to_tensor(s.bev_image) for s in batch], dim=0)
    return {
        "samples": list(batch),
        "bev_image": bev,
        "has_gt": all(s.has_gt for s in batch),
    }


__all__ = ["bev_to_tensor", "collate_samples", "module_device"]
