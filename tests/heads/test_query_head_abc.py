"""``QueryHead`` ABC contract — defaults, abstract enforcement, freeze API, nn.Module-ness."""
from __future__ import annotations

import numpy as np
import pytest
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import QueryHead
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polyline3D
from data.sample import Sample


class _SentinelQueryHead(QueryHead):
    """Minimal concrete ``QueryHead`` used to exercise the ABC contract.

    Owns a ``classifier`` exposing ``freeze_all_except`` so the default
    :meth:`QueryHead.freeze_all_except_class` impl has a hook to defer to.
    """

    name = "sentinel_query_head"
    output_element_types = (ElementType.MARKING_LINE,)

    def __init__(self) -> None:
        super().__init__()
        self.classifier = _StubPerClassClassifier(["a", "b"])

    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        return [
            MapElement(
                element_type=ElementType.MARKING_LINE,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64), frame="utm"),
                attributes={"_branches_seen": sorted(features_per_branch.keys())},
                confidence=1.0,
                source=SourceInfo(branch="", head=self.name, sample_id=sample.key),
            )
        ]

    def compute_loss(
        self,
        features_per_branch: dict[str, torch.Tensor],
        samples: list[Sample],
    ) -> torch.Tensor:
        return features_per_branch["ground"].sum() * 0.0


class _StubPerClassClassifier(nn.Module):
    """Tiny stand-in matching the ``freeze_all_except`` contract used by the default impl."""

    def __init__(self, class_names: list[str]) -> None:
        super().__init__()
        self.class_names = list(class_names)
        self._heads = nn.ModuleDict({c: nn.Linear(2, 1) for c in self.class_names})

    def freeze_all_except(self, class_name: str) -> None:
        for c, head in self._heads.items():
            for p in head.parameters():
                p.requires_grad = c == class_name


def _sample() -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=None,
        gt_elements=None,
    )


def test_attend_to_defaults_to_ground():
    """Phase-1 default: a fresh subclass attends only to the ground branch."""
    head = _SentinelQueryHead()
    assert head.attend_to == ["ground"]


def test_subclass_can_override_attend_to():
    """``attend_to`` is a class attribute — subclasses can extend it for multi-modal heads."""

    class MultiModal(_SentinelQueryHead):
        attend_to = ["ground", "aerial", "camera"]

    assert MultiModal().attend_to == ["ground", "aerial", "camera"]


def test_cannot_instantiate_without_implementing_abstract_methods():
    """``QueryHead`` is abstract — both ``forward_inference`` and ``compute_loss`` must be implemented."""

    class MissingForward(QueryHead):
        name = "missing_forward"
        output_element_types = (ElementType.CURB,)

        def compute_loss(self, features_per_branch, samples):
            return torch.tensor(0.0)

    class MissingLoss(QueryHead):
        name = "missing_loss"
        output_element_types = (ElementType.CURB,)

        def forward_inference(self, features_per_branch, sample):
            return []

    with pytest.raises(TypeError):
        MissingForward()
    with pytest.raises(TypeError):
        MissingLoss()


def test_is_an_nn_module_with_state_dict_and_parameters():
    """A ``QueryHead`` is an ``nn.Module`` — owns a state_dict and parameter iterator."""
    head = _SentinelQueryHead()
    assert isinstance(head, nn.Module)
    state = head.state_dict()
    assert any("classifier" in k for k in state.keys())
    params = list(head.parameters())
    assert len(params) > 0
    assert all(isinstance(p, torch.Tensor) for p in params)


def test_freeze_all_except_class_defers_to_classifier():
    """``freeze_all_except_class`` freezes every per-class head except the named one."""
    head = _SentinelQueryHead()
    head.freeze_all_except_class("a")
    for cls_name, sub in head.classifier._heads.items():
        for p in sub.parameters():
            assert p.requires_grad == (cls_name == "a")


def test_freeze_all_except_class_raises_when_no_classifier():
    """A subclass without a ``self.classifier`` exposing ``freeze_all_except`` must override."""

    class NoClassifierHead(QueryHead):
        name = "no_classifier"
        output_element_types = (ElementType.CURB,)

        def forward_inference(self, features_per_branch, sample):
            return []

        def compute_loss(self, features_per_branch, samples):
            return torch.tensor(0.0)

    with pytest.raises(NotImplementedError):
        NoClassifierHead().freeze_all_except_class("x")


def test_forward_inference_receives_features_per_branch_dict():
    """The dispatch shape matches the multi-modal contract — keyed by branch modality."""
    head = _SentinelQueryHead()
    sample = _sample()
    features = {"ground": torch.zeros(1, 4, 8, 8)}
    elements = head.forward_inference(features, sample)
    assert len(elements) == 1
    assert elements[0].attributes["_branches_seen"] == ["ground"]


def test_compute_loss_returns_scalar_tensor():
    head = _SentinelQueryHead()
    sample = _sample()
    features = {"ground": torch.ones(1, 4, 8, 8)}
    loss = head.compute_loss(features, [sample])
    assert isinstance(loss, torch.Tensor)
    assert loss.ndim == 0
