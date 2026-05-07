"""``QueryHead._require_gt_batch`` — direct unit test for the shared GT guard.

Every concrete head's ``compute_loss`` opens with this helper so the empty-batch /
inference-only error messages stay consistent. ``test_compute_loss.py`` covers it through
the heads; this test pins the helper's contract directly so a refactor that drops the
empty-list check (or moves it after the per-sample loop) gets caught here.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose
from branches.base import QueryHead
from core.element_types import ElementType
from data.sample import Sample


class _BareHead(QueryHead):
    name = "bare"
    output_element_types = (ElementType.CURB,)

    def forward_inference(self, features_per_branch, sample):
        return []

    def compute_loss(self, features_per_branch, sample):
        return torch.zeros(())


def _inference_sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=None,
    )


def test_require_gt_batch_rejects_empty_samples_list():
    """Empty list is a programmer error — targets builders need ≥ 1 sample."""
    with pytest.raises(ValueError, match="non-empty samples list"):
        _BareHead()._require_gt_batch([])


def test_require_gt_batch_rejects_inference_only_sample():
    """``gt_elements=None`` raises via ``Sample.require_gt`` — supervised loss needs GT."""
    with pytest.raises(ValueError, match="requires sample.gt_elements"):
        _BareHead()._require_gt_batch([_inference_sample()])
