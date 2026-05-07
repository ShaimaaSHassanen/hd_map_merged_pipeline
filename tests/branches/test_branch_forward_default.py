"""``Branch.forward_features`` invariants — post-PR-5 the only ABC-level forward path.

PR-5 deleted the ``Branch.forward()`` shim and ``Branch.heads`` ``ModuleDict`` — branches
are pure feature extractors. Inference dispatch (heads + post-stamp) lives at the
trainer / runner level. The remaining branch-side invariants are:

- ``forward_features`` allocates on ``module_device(self)``, so ``branch.to(device)``
  propagates through.
- ``AerialBranch.forward_features`` is intentionally NYI and raises directly (no inherited
  default to swallow the exception).
"""
from __future__ import annotations

import numpy as np
import pytest
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import Branch
from data.sample import Sample
from loaders.bev_image import BEV_SIZE_PX


def _bare_sample() -> Sample:
    """Inference-mode ``Sample`` — no GT, zero BEV, empty PC. Cheap; backbone never runs."""
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8),
        gt_elements=None,
    )


class _DeviceAwareBranch(Branch):
    """Branch whose ``forward_features`` allocates its output on ``module_device(self)``."""

    name = "device_aware"
    modality = "ground"

    def __init__(self) -> None:
        super().__init__()
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        from data.collate import module_device
        return torch.zeros(1, device=module_device(self))


def test_forward_features_uses_module_device_on_cpu():
    """``forward_features`` allocates on the branch's parameter device — pinned on CPU."""
    branch = _DeviceAwareBranch().to("cpu")
    features = branch.forward_features(_bare_sample())
    assert features.device.type == next(branch.parameters()).device.type == "cpu"


@pytest.mark.skipif(not torch.cuda.is_available(), reason="cuda not available")
def test_forward_features_tracks_module_device_to_cuda():
    """After ``branch.to('cuda')``, ``forward_features`` returns a cuda tensor.

    Guards against hard-coded ``'cpu'`` device strings inside ``forward_features``. The
    trainer dispatch relies on a single ``branch.to(device)`` propagating through.
    """
    branch = _DeviceAwareBranch().to("cuda")
    features = branch.forward_features(_bare_sample())
    assert features.device.type == "cuda"


@pytest.mark.skipif(not torch.cuda.is_available(), reason="cuda not available")
def test_ground_branch_forward_features_tracks_module_device_to_cuda():
    """End-to-end pin: real ``GroundBranch`` honors ``branch.to('cuda')``.

    Catches regressions in the BEV → tensor → crop → backbone path where any step might
    forget ``module_device(self)`` and fall back to CPU.
    """
    pytest.importorskip("transformers")
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401

    torch.manual_seed(0)
    branch = GroundBranch(
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
    ).to("cuda")
    branch.eval()

    sample = _bare_sample()
    rng = np.random.default_rng(0)
    sample.bev_image = rng.integers(0, 255, size=(BEV_SIZE_PX, BEV_SIZE_PX, 3), dtype=np.uint8)

    with torch.no_grad():
        features = branch.forward_features(sample)
    assert features.device.type == "cuda"


def test_aerial_branch_forward_features_raises_not_implemented():
    """``AerialBranch.forward_features`` is intentionally NYI — calling it raises directly."""
    from branches.aerial.branch import AerialBranch
    import branches.aerial  # noqa: F401  (registry side-effects)

    branch = AerialBranch()
    sample = _bare_sample()

    with pytest.raises(NotImplementedError, match="forward_features is not implemented"):
        branch.forward_features(sample)
