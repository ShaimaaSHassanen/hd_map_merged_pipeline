"""``Branch.modality`` semantics + dict-key fallback in ``Branch.forward``.

PR-3b adds ``Branch.modality: str = ""`` so heads can declare ``attend_to=["ground"]``
(the modality alias) independently of the registry name (``"ground_2_5d"``). The default
``Branch.forward`` keys the ``features_per_branch`` dict by ``self.modality`` if set, or
falls back to ``self.name``. These tests pin both halves of that contract.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import Branch, Head
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.sample import Sample


class _RecordingHead(Head):
    """Head that records the ``features_per_branch`` keys it was called with."""

    name = "recorder"
    output_element_types = (ElementType.CURB,)

    def __init__(self) -> None:
        super().__init__()
        self.received_keys: list[list[str]] = []
        self._param = nn.Parameter(torch.zeros(1))

    def forward_inference(self, features, sample: Sample) -> list[MapElement]:
        self.received_keys.append(sorted(features.keys()))
        return [
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                attributes={},
            )
        ]

    def compute_loss(self, features, sample: Sample) -> torch.Tensor:  # pragma: no cover
        raise NotImplementedError


class _ModalityBranch(Branch):
    """Stub branch with an explicit ``modality`` distinct from its ``name``."""

    name = "ground_2_5d"
    modality = "ground"

    def __init__(self) -> None:
        super().__init__(enabled_heads=["recorder"])
        self.register_head(_RecordingHead())
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        return torch.zeros(1)

    def compute_loss(self, sample: Sample):  # pragma: no cover
        return {}


class _NoModalityBranch(Branch):
    """Stub branch where ``modality`` is left at the empty default — name should be used."""

    name = "fallback_branch"
    # ``modality`` not overridden — inherits ``""`` from ``Branch``.

    def __init__(self) -> None:
        super().__init__(enabled_heads=["recorder"])
        self.register_head(_RecordingHead())
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        return torch.zeros(1)

    def compute_loss(self, sample: Sample):  # pragma: no cover
        return {}


def _bare_sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=None,
        gt_elements=None,
    )


def test_ground_branch_modality_is_ground():
    """Concrete pin: the production ``GroundBranch.modality`` is the ``"ground"`` alias."""
    from branches.ground.branch import GroundBranch
    assert GroundBranch.modality == "ground"
    # And it's distinct from the registry name — that's why the alias exists at all.
    assert GroundBranch.modality != GroundBranch.name


def test_aerial_branch_modality_is_aerial():
    """Concrete pin: the ``AerialBranch.modality`` alias is ``"aerial"`` (not the registry name)."""
    from branches.aerial.branch import AerialBranch
    assert AerialBranch.modality == "aerial"
    assert AerialBranch.modality != AerialBranch.name


def test_branch_base_class_modality_default_is_empty_string():
    """Sentinel: the ABC default is ``""``; subclasses must opt in to use the alias."""
    assert Branch.modality == ""


def test_forward_keys_features_dict_by_modality_when_set():
    """``Branch.forward`` packages features under ``self.modality`` when the alias is set."""
    branch = _ModalityBranch()
    branch.forward(_bare_sample())
    head = branch.heads["recorder"]
    assert head.received_keys == [["ground"]]


def test_forward_falls_back_to_name_when_modality_is_empty():
    """When ``modality`` is the empty default, the dict key is ``self.name`` instead.

    The fallback exists so a future branch can ship without an alias and still run through
    the default ``forward`` — heads that hard-code modality strings just won't match it.
    """
    branch = _NoModalityBranch()
    branch.forward(_bare_sample())
    head = branch.heads["recorder"]
    assert head.received_keys == [["fallback_branch"]]
