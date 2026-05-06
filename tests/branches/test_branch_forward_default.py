"""ABC-level invariants of ``Branch.forward`` after PR-2's split into ``forward_features`` + dispatch.

The default ``Branch.forward`` is now load-bearing for Phase 1's cross-modal dispatch — every
concrete branch (other than ones with branch-specific decoder ordering) inherits it. These tests
pin the contract at the base class so subclasses can rely on it without retesting:

- ``forward()`` calls ``forward_features(sample)`` exactly once and packages the result in a
  single-modality ``features_per_branch: dict[str, Tensor]`` keyed by ``branch.modality``
  (PR-3b contract). Every enabled head's ``forward_inference`` receives the same dict.
- Heads execute in ``nn.ModuleDict`` insertion order; outputs are concatenated in that order.
- Errors raised inside ``forward_features`` propagate (covers ``AerialBranch``'s NYI raise).
- ``forward_features`` honors ``module_device(self)`` so ``branch.to(device)`` works.

Uses the existing stub-branch pattern from ``tests/branches/test_branch_requires.py`` and
``tests/training/test_trainer_device.py`` — concrete branch backbones are too heavy for an
ABC-level assertion.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch
from torch import nn

from _fixtures import empty_pc, pose
from branches.base import Branch, Head
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polyline3D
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


class _RecordingHead(Head):
    """Head that records the feature tensor it was called with and emits one ``MapElement``.

    Used to assert the ABC contract: every enabled head receives exactly the tensor that
    ``forward_features`` produced (object identity, not just value equality), and heads run in
    insertion order.
    """

    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name
        self.output_element_types = (ElementType.CURB,)
        self.received: list[torch.Tensor] = []
        self.call_log: list[str] = []
        # A trainable param so ``module_device`` works on the parent branch.
        self._param = nn.Parameter(torch.zeros(1))

    def forward_inference(self, features, sample: Sample) -> list[MapElement]:
        self.received.append(features)
        self.call_log.append(self.name)
        return [
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                attributes={"head": self.name},
            )
        ]

    def compute_loss(self, features, sample: Sample) -> torch.Tensor:  # pragma: no cover
        raise NotImplementedError


class _SentinelBranch(Branch):
    """Branch whose ``forward_features`` returns a sentinel tensor — no real backbone."""

    name = "sentinel"

    def __init__(self, head_names: list[str], sentinel: torch.Tensor | None = None) -> None:
        super().__init__(enabled_heads=head_names)
        self._sentinel = sentinel if sentinel is not None else torch.tensor([42.0])
        self._forward_features_calls = 0
        for hn in head_names:
            # ``register_head`` honors enabled_heads insertion order via ``nn.ModuleDict``.
            self.register_head(_RecordingHead(hn))
        # Branch-level param so ``branch.to(device)`` actually moves something measurable.
        self._branch_param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        self._forward_features_calls += 1
        return self._sentinel

    def compute_loss(self, sample: Sample):  # pragma: no cover — not exercised here
        return {}


def test_default_forward_calls_forward_features_once_and_passes_features_per_branch_to_every_head():
    """``Branch.forward`` runs ``forward_features`` exactly once; every head sees the same dict.

    PR-3b changed the dispatch shape: heads receive ``features_per_branch: dict[str, Tensor]``
    keyed by ``branch.modality`` (or ``branch.name`` when no modality alias is set). Object
    identity of the inner tensor is preserved — the dict points at the exact tensor that
    ``forward_features`` produced.
    """
    branch = _SentinelBranch(head_names=["a", "b", "c"])
    sentinel = branch._sentinel
    sample = _bare_sample()

    elements = branch.forward(sample)

    assert branch._forward_features_calls == 1
    modality_key = branch.modality or branch.name
    for head_name in ("a", "b", "c"):
        head = branch.heads[head_name]
        assert len(head.received) == 1
        received = head.received[0]
        assert isinstance(received, dict)
        assert list(received.keys()) == [modality_key]
        # Object identity inside the dict: the head got the exact tensor ``forward_features`` produced.
        assert received[modality_key] is sentinel
    assert [el.attributes["head"] for el in elements] == ["a", "b", "c"]


def test_default_forward_iterates_heads_in_insertion_order():
    """Head dispatch order matches ``nn.ModuleDict`` insertion order — Phase 1 outputs depend on it."""
    branch = _SentinelBranch(head_names=["z_first", "a_second", "m_third"])
    sample = _bare_sample()

    branch.forward(sample)

    combined_log = [name for h in branch.heads.values() for name in h.call_log]
    assert combined_log == ["z_first", "a_second", "m_third"]


def test_default_forward_returns_empty_list_when_no_heads_enabled():
    """A branch with zero registered heads returns ``[]`` — and still calls ``forward_features``."""
    branch = _SentinelBranch(head_names=[])
    sample = _bare_sample()

    elements = branch.forward(sample)

    assert elements == []
    assert branch._forward_features_calls == 1


def test_default_forward_propagates_forward_features_error():
    """If ``forward_features`` raises, ``forward`` does not swallow it (head dispatch is skipped)."""

    class _RaisingBranch(Branch):
        name = "raising"

        def __init__(self) -> None:
            super().__init__(enabled_heads=["never"])
            # Register a head so we can detect whether the loop ran.
            self.register_head(_RecordingHead("never"))
            self._branch_param = nn.Parameter(torch.zeros(1))

        def forward_features(self, sample: Sample) -> torch.Tensor:
            raise NotImplementedError("not implemented yet")

        def compute_loss(self, sample: Sample):  # pragma: no cover
            return {}

    branch = _RaisingBranch()
    sample = _bare_sample()

    with pytest.raises(NotImplementedError, match="not implemented yet"):
        branch.forward(sample)
    # Head dispatch must not have run.
    assert branch.heads["never"].received == []


def test_aerial_branch_forward_features_raises_not_implemented():
    """``AerialBranch.forward_features`` is intentionally NYI — calling it raises directly."""
    from branches.aerial.branch import AerialBranch
    import branches.aerial  # noqa: F401  (registry side-effects)

    branch = AerialBranch(enabled_heads=[])
    sample = _bare_sample()

    with pytest.raises(NotImplementedError, match="forward_features is not implemented"):
        branch.forward_features(sample)


def test_aerial_branch_forward_propagates_not_implemented_via_inherited_default():
    """The inherited ``Branch.forward`` reaches ``forward_features`` and surfaces its NYI raise.

    Locks in PR-2's contract: after the refactor, ``AerialBranch`` no longer overrides
    ``forward()`` — the failure must come from the base class default, not a custom override.
    """
    from branches.aerial.branch import AerialBranch
    import branches.aerial  # noqa: F401

    branch = AerialBranch(enabled_heads=[])
    sample = _bare_sample()

    with pytest.raises(NotImplementedError, match="forward_features is not implemented"):
        branch.forward(sample)


class _DeviceAwareBranch(Branch):
    """Branch whose ``forward_features`` allocates its output on ``module_device(self)``.

    Pinned separately from ``_SentinelBranch`` because the latter returns a fixed-device
    sentinel — perfectly fine for dispatch tests but useless for device-tracking tests.
    """

    name = "device_aware"

    def __init__(self) -> None:
        super().__init__(enabled_heads=[])
        self._param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        from data.collate import module_device
        return torch.zeros(1, device=module_device(self))

    def compute_loss(self, sample: Sample):  # pragma: no cover
        return {}


def test_forward_features_uses_module_device_on_cpu():
    """``forward_features`` allocates on the branch's parameter device — pinned on CPU."""
    branch = _DeviceAwareBranch().to("cpu")
    features = branch.forward_features(_bare_sample())
    assert features.device.type == next(branch.parameters()).device.type == "cpu"


@pytest.mark.skipif(not torch.cuda.is_available(), reason="cuda not available")
def test_forward_features_tracks_module_device_to_cuda():
    """After ``branch.to('cuda')``, ``forward_features`` returns a cuda tensor.

    Guards against hard-coded ``'cpu'`` device strings inside ``forward_features``. PR-4's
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
        enabled_heads=["curbs"],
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


class _UnstampedHead(Head):
    """Head that emits two elements: one with empty ``SourceInfo.branch``, one with a stamp.

    The PR-3b Option-A contract: heads emit ``SourceInfo(branch="", head=self.name, ...)``;
    the dispatching ``Branch.forward`` post-stamps ``branch=branch.name``. To prove the
    post-stamp **only fills empty fields and never overwrites a head-set value**, this stub
    emits one of each.
    """

    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name
        self.output_element_types = (ElementType.CURB,)
        self._param = nn.Parameter(torch.zeros(1))

    def forward_inference(self, features, sample: Sample) -> list[MapElement]:
        return [
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                attributes={"label": "needs-stamp"},
                source=SourceInfo(branch="", head=self.name, sample_id=sample.key),
            ),
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.zeros((2, 3), dtype=np.float64)),
                attributes={"label": "preserved"},
                source=SourceInfo(branch="explicit-override", head=self.name, sample_id=sample.key),
            ),
        ]

    def compute_loss(self, features, sample: Sample) -> torch.Tensor:  # pragma: no cover
        raise NotImplementedError


class _DispatchStampingBranch(Branch):
    """Branch that returns a sentinel feature tensor and registers ``_UnstampedHead``."""

    name = "stamp_test_branch"

    def __init__(self) -> None:
        super().__init__(enabled_heads=["unstamped"])
        self.register_head(_UnstampedHead("unstamped"))
        self._branch_param = nn.Parameter(torch.zeros(1))

    def forward_features(self, sample: Sample) -> torch.Tensor:
        return torch.zeros(1)

    def compute_loss(self, sample: Sample):  # pragma: no cover
        return {}


def test_default_forward_stamps_branch_name_on_elements_with_empty_branch_field():
    """``Branch.forward`` post-stamps ``SourceInfo.branch=self.name`` on each emitted element
    whose ``source.branch`` is empty.

    Locks in PR-3b's Option-A architectural decision (heads emit ``branch=""``; dispatcher
    fills it). Phase 4's multi-modal heads can declare ``attend_to=["ground", "camera"]``
    without baking their dispatch-owner's name into the head body — the dispatcher always
    knows it.
    """
    branch = _DispatchStampingBranch()
    elements = branch.forward(_bare_sample())

    assert len(elements) == 2
    needs_stamp = next(el for el in elements if el.attributes["label"] == "needs-stamp")
    assert needs_stamp.source.branch == "stamp_test_branch"
    assert needs_stamp.source.head == "unstamped"


def test_default_forward_does_not_overwrite_a_head_set_branch_field():
    """If a head emits ``SourceInfo`` with a non-empty ``branch``, the dispatcher leaves it
    alone. Pins that the post-stamp is *fill-empty*, not *unconditional-overwrite* —
    head-set explicit values (e.g. cross-branch joint emissions, future use cases) survive.
    """
    branch = _DispatchStampingBranch()
    elements = branch.forward(_bare_sample())

    preserved = next(el for el in elements if el.attributes["label"] == "preserved")
    assert preserved.source.branch == "explicit-override"
