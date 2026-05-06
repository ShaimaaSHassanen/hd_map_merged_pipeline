"""Direct-instantiation tests for the reusable BEV ``QueryHead`` parents.

PR-3b extracts the shared dispatch logic for the five ground-attending heads into
:class:`heads._bev_bases.BEVBinaryDetectorQueryHead` and
:class:`heads._bev_bases.BEVPerClassClassifierQueryHead`. Concrete heads only declare
``name``, ``output_element_types``, ``element_type`` and (for classifiers)
``default_classes`` — every behaviour-bearing line lives in the parent.

Pinning the parent contract directly here lets us catch regressions in the shared dispatch
without exercising every concrete subclass. Also pins the
``compute_loss(features_per_branch, sample)`` NotImplementedError raise — PR-4 will lift
loss computation into per-head dispatch and these raises should disappear together.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose
from core.element import MapElement
from core.element_types import ElementType
from data.sample import Sample
from heads._bev_bases import BEVBinaryDetectorQueryHead, BEVPerClassClassifierQueryHead


class _DetectorOnly(BEVBinaryDetectorQueryHead):
    name = "detector_only"
    output_element_types = (ElementType.CURB,)
    element_type = ElementType.CURB
    min_pixels = 4


class _ClassifierOnly(BEVPerClassClassifierQueryHead):
    name = "classifier_only"
    output_element_types = (ElementType.MARKING_LINE,)
    element_type = ElementType.MARKING_LINE
    default_classes = ["solid", "dashed"]
    min_pixels = 4


def _bare_sample(image_size: int = 32) -> Sample:
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((image_size, image_size, 3), dtype=np.uint8),
        gt_elements=None,
    )


def _features(in_channels: int, size: int = 16) -> torch.Tensor:
    torch.manual_seed(0)
    return torch.randn(1, in_channels, size, size)


def test_detector_attend_to_defaults_to_ground():
    """The detector parent's ``attend_to`` defaults to ``['ground']`` for Phase 1."""
    head = _DetectorOnly(in_channels=8)
    assert head.attend_to == ["ground"]


def test_classifier_attend_to_defaults_to_ground():
    head = _ClassifierOnly(in_channels=8)
    assert head.attend_to == ["ground"]


def test_detector_forward_returns_single_channel_logits():
    """``forward(features)`` keeps the legacy ``(B, 1, H, W)`` shape used by ``compute_loss_batch``."""
    head = _DetectorOnly(in_channels=8)
    features = _features(8)
    logits = head.forward(features)
    assert logits.shape == (1, 1, features.shape[-2], features.shape[-1])


def test_classifier_forward_returns_per_class_dict():
    """Classifier ``forward(features)`` returns ``{class: (B, 1, H, W)}`` — independent weights."""
    head = _ClassifierOnly(in_channels=8)
    features = _features(8)
    logits = head.forward(features)
    assert set(logits.keys()) == {"solid", "dashed"}
    for cls_logits in logits.values():
        assert cls_logits.shape == (1, 1, features.shape[-2], features.shape[-1])


def test_detector_forward_inference_pulls_ground_modality_from_dict():
    """``forward_inference`` reads the ``"ground"`` key — not arbitrary positional indexing."""
    head = _DetectorOnly(in_channels=8)
    sample = _bare_sample(image_size=16)
    features = _features(8, size=16)
    elements = head.forward_inference({"ground": features}, sample)
    assert isinstance(elements, list)
    for el in elements:
        assert isinstance(el, MapElement)
        assert el.element_type is ElementType.CURB


def test_detector_forward_inference_keys_other_than_ground_ignored():
    """Extra branch keys in the dict do not affect output — head reads only its modality."""
    head = _DetectorOnly(in_channels=8)
    sample = _bare_sample(image_size=16)
    features = _features(8, size=16)
    elements_solo = head.forward_inference({"ground": features}, sample)
    elements_extra = head.forward_inference(
        {"ground": features, "aerial": torch.zeros(1, 8, 16, 16)}, sample
    )
    assert len(elements_solo) == len(elements_extra)


def test_detector_forward_inference_missing_ground_raises_keyerror():
    """If ``features_per_branch`` lacks the ``"ground"`` key, dict access raises ``KeyError``."""
    head = _DetectorOnly(in_channels=8)
    sample = _bare_sample(image_size=16)
    with pytest.raises(KeyError):
        head.forward_inference({"aerial": torch.zeros(1, 8, 16, 16)}, sample)


def test_classifier_forward_inference_tags_each_element_with_its_kind():
    """Per-class classifier emits one set of elements per class, tagged via ``attributes.kind``.

    Also pins the Option-A ``SourceInfo`` invariant on the classifier dispatch path (line
    129 of ``_bev_bases.py``, distinct from the detector path at line 73): heads emit
    ``branch=""`` and let the dispatcher post-stamp. Bias-saturation here forces the binary
    mask non-empty so the ``SourceInfo`` construction is reached without a ``NameError`` or
    other latent bug — the same kind of regression the road-topology head had.
    """
    head = _ClassifierOnly(in_channels=8)
    sample = _bare_sample(image_size=16)
    # Drive a high-confidence class output by biasing one head's weight large.
    with torch.no_grad():
        head.classifier._heads["solid"].bias.fill_(100.0)
        head.classifier._heads["dashed"].bias.fill_(-100.0)
    features = _features(8, size=16)
    elements = head.forward_inference({"ground": features}, sample)
    kinds = {el.attributes.get("kind") for el in elements}
    # Only the saturated class produces above-threshold pixels; the other is empty.
    assert kinds == {"solid"}
    assert elements[0].source.branch == ""
    assert elements[0].source.head == head.name


def test_classifier_freeze_all_except_class_uses_inherited_classifier_attribute():
    """``QueryHead.freeze_all_except_class`` works because the parent owns ``self.classifier``."""
    head = _ClassifierOnly(in_channels=8)
    head.freeze_all_except_class("solid")
    for cls_name, sub in head.classifier._heads.items():
        for p in sub.parameters():
            assert p.requires_grad == (cls_name == "solid")


def test_detector_compute_loss_raises_not_implemented():
    """PR-4 will implement per-head loss; until then, the dict-signature path raises."""
    head = _DetectorOnly(in_channels=8)
    sample = _bare_sample()
    with pytest.raises(NotImplementedError, match="GroundBranch.compute_loss_batch"):
        head.compute_loss({"ground": _features(8)}, sample)


def test_classifier_compute_loss_raises_not_implemented():
    head = _ClassifierOnly(in_channels=8)
    sample = _bare_sample()
    with pytest.raises(NotImplementedError, match="GroundBranch.compute_loss_batch"):
        head.compute_loss({"ground": _features(8)}, sample)


def test_classifier_uses_default_classes_when_none_supplied():
    """Subclass-defined ``default_classes`` populate the per-class classifier."""
    head = _ClassifierOnly(in_channels=8)
    assert head.classes == ["solid", "dashed"]


def test_classifier_explicit_classes_override_defaults():
    """Explicit ``classes=`` kwarg replaces ``default_classes`` (used by configs)."""
    head = _ClassifierOnly(in_channels=8, classes=["only_one"])
    assert head.classes == ["only_one"]
    assert set(head.classifier.class_names) == {"only_one"}


def test_detector_min_pixels_override_takes_effect():
    """``min_pixels`` constructor kwarg overrides the class default."""
    head = _DetectorOnly(in_channels=8, min_pixels=999)
    assert head.min_pixels == 999


def test_detector_source_info_leaves_branch_unset_for_dispatcher_to_stamp():
    """Heads emit ``SourceInfo.branch=""`` so the dispatcher (``Branch.forward`` /
    pipeline runner) can post-stamp the owning branch's name. Locks in PR-3b's
    Option-A architectural decision: heads are modality-agnostic and don't know
    their owning branch's registry name. The head's own ``name`` is set at the
    head-level and is the only attribution available pre-dispatch.
    """
    head = _DetectorOnly(in_channels=8)
    sample = _bare_sample(image_size=16)
    with torch.no_grad():
        head.head.bias.fill_(100.0)
    features = _features(8, size=16)
    elements = head.forward_inference({"ground": features}, sample)
    assert len(elements) >= 1
    assert elements[0].source.branch == ""
    assert elements[0].source.head == head.name
