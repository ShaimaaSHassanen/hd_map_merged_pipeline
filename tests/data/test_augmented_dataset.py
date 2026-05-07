"""``AugmentedDataset`` — wraps a base dataset, applies an augmenter chain on every read.

Pins:

- ``len`` is preserved.
- Empty augmenter list → identity passthrough.
- Augmenters fire in declared order (verified by recording the calls).
- ``deterministic=True`` produces the same Sample for the same index across calls.
- Default (``deterministic=False``) runs vary across calls (regression vs. accidental seed
  fixing).
"""
from __future__ import annotations

import numpy as np
import torch.utils.data

from _fixtures import empty_pc, pose
from data.augmentations.base import Augmenter
from data.augmented_dataset import AugmentedDataset
from data.sample import Sample


class _ListDataset(torch.utils.data.Dataset):
    def __init__(self, items):
        self.items = items

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        return self.items[i]


class _RecordingAug(Augmenter):
    """Records the ``id(sample)`` of each call so chain ordering can be asserted."""

    def __init__(self, tag: str, log: list):
        self.tag = tag
        self.log = log

    def __call__(self, sample, rng):
        self.log.append(self.tag)
        return sample


class _RngDrivenAug(Augmenter):
    """Reads a random integer from the rng and writes it to the BEV — exercises seed determinism."""

    def __call__(self, sample, rng):
        v = int(rng.integers(0, 200))
        sample.bev_image = np.full_like(sample.bev_image, v)
        return sample


def _bev_sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((4, 4, 3), dtype=np.uint8),
        gt_elements=[],
    )


def test_len_is_preserved_and_empty_chain_passes_through():
    """``len`` mirrors the base. With no augmenters every sample comes back identical."""
    base = _ListDataset([_bev_sample(), _bev_sample(), _bev_sample()])
    wrapped = AugmentedDataset(base, augmenters=[])
    assert len(wrapped) == 3
    s0 = wrapped[0]
    np.testing.assert_array_equal(s0.bev_image, np.zeros((4, 4, 3), dtype=np.uint8))


def test_augmenters_apply_in_declared_order():
    """The chain calls augmenters in list order — pin this to defend the contract."""
    base = _ListDataset([_bev_sample()])
    log: list[str] = []
    aug_a = _RecordingAug("A", log)
    aug_b = _RecordingAug("B", log)
    wrapped = AugmentedDataset(base, augmenters=[aug_a, aug_b], deterministic=True)
    _ = wrapped[0]
    assert log == ["A", "B"]


def test_deterministic_produces_same_output_across_calls():
    """``deterministic=True`` → same index, same augmented bytes across repeated reads.

    The default (``deterministic=False``) draws fresh per-epoch entropy each call; the
    deterministic mode pins it so test assertions don't flake.
    """
    aug = _RngDrivenAug()

    base = _ListDataset([_bev_sample()])
    wrapped_det = AugmentedDataset(base, augmenters=[aug], deterministic=True)
    first = wrapped_det[0].bev_image.copy()
    base.items = [_bev_sample()]
    second = wrapped_det[0].bev_image.copy()
    np.testing.assert_array_equal(first, second)


def test_non_deterministic_varies_across_calls():
    """Default (``deterministic=False``) — different reads of the same index draw different rng entropy.

    Catches a regression where the RNG seed is accidentally fixed (which would defeat the
    point of stochastic augmentation).
    """
    aug = _RngDrivenAug()

    fresh_base = _ListDataset([_bev_sample()])
    wrapped_nd = AugmentedDataset(fresh_base, augmenters=[aug], deterministic=False)
    first = wrapped_nd[0].bev_image.copy()
    fresh_base.items = [_bev_sample()]
    # Try a few times — collision is theoretically possible (1/200 chance on a single byte
    # value), but across multiple reads the probability of all-equal becomes negligible.
    differs = False
    for _ in range(5):
        fresh_base.items = [_bev_sample()]
        nxt = wrapped_nd[0].bev_image.copy()
        if not np.array_equal(nxt, first):
            differs = True
            break
    assert differs, "non-deterministic mode produced identical output 5 times in a row"
