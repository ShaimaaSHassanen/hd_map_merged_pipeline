"""``AugmentedDataset`` — wraps a base dataset, applies an augmenter chain on every read.

Used at *training* time only. Wire pattern (in train scripts):

```python
base = dataset_from_config(raw["dataset"])  # 3DHD with split="train"
augmenters = build_augmenters_from_config(raw["augmentation"]["bev"])
train_dataset = AugmentedDataset(base, augmenters)  # pass to BranchTrainer

val = dataset_from_config(raw["val_dataset"])  # 3DHD with split="val"
# val_dataset stays raw — augmentation is a regularizer for training, not a property of data.
```

Each ``__getitem__`` call advances the internal RNG (seeded from the base index for
determinism in tests and reproducibility in shuffled DataLoaders).
"""
from __future__ import annotations

import numpy as np
import torch.utils.data

from data.augmentations.base import Augmenter
from data.sample import Sample


class AugmentedDataset(torch.utils.data.Dataset):
    """Wrap a ``BaseDataset`` so each read passes the ``Sample`` through an augmenter chain.

    The wrapped dataset's ``__len__`` is preserved. ``__getitem__(i)`` returns the
    base sample with each augmenter applied in order; the ``rng`` is seeded from
    ``(seed, i)`` so the same index produces the same augmentation sequence within an
    epoch (helpful for reproducibility) but varies across epochs as the seed advances.

    Set ``deterministic=True`` to use a constant per-index seed (tests).
    """

    def __init__(
        self,
        base: torch.utils.data.Dataset,
        augmenters: list[Augmenter],
        *,
        seed: int = 0,
        deterministic: bool = False,
    ) -> None:
        self.base = base
        self.augmenters = list(augmenters)
        self._seed = int(seed)
        self._deterministic = bool(deterministic)

    def __len__(self) -> int:
        return len(self.base)

    def __getitem__(self, index: int) -> Sample:
        sample = self.base[index]
        if not self.augmenters:
            return sample
        epoch_seed = 0 if self._deterministic else int(np.random.SeedSequence().entropy)
        rng = np.random.default_rng((self._seed, epoch_seed, index))
        for augmenter in self.augmenters:
            sample = augmenter(sample, rng)
        return sample


__all__ = ["AugmentedDataset"]
