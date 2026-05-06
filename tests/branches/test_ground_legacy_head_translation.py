"""``GroundBranch.__init__`` legacy-name → new-key translation contract.

PR-3b adds ``_LEGACY_HEAD_NAME_TO_NEW_KEY`` so existing configs keep working with the new
top-level head registry. The translation table is load-bearing for the
``configs/training/train_ground.yaml`` enabled-heads list. PR-3c retires it once configs
migrate to the new keys directly — pin both happy and sad paths so the eventual deletion
is mechanical.

Skips the ``transformers`` import so MiT-B0 can be instantiated. Each test instantiates
``GroundBranch`` with a single legacy head name and asserts the registered head is the new
top-level concrete class.
"""
from __future__ import annotations

import pytest

pytest.importorskip("transformers")

from heads.curbs import CurbsHead
from heads.marking_line import MarkingLineClassifierHead, MarkingLineDetectorHead
from heads.marking_polygon import MarkingPolygonClassifierHead, MarkingPolygonDetectorHead
from heads.road_topology import RoadTopologyHead


_LEGACY_TO_NEW_CLASS = {
    "curbs": CurbsHead,
    "marking_line_detector": MarkingLineDetectorHead,
    "marking_line_classifier": MarkingLineClassifierHead,
    "marking_polygon_detector": MarkingPolygonDetectorHead,
    "marking_polygon_classifier": MarkingPolygonClassifierHead,
    "road_topology": RoadTopologyHead,
}


def _build_branch(enabled_heads: list[str]):
    from branches.ground.branch import GroundBranch
    import branches.ground  # noqa: F401  (registry side-effects)

    return GroundBranch(
        enabled_heads=enabled_heads,
        backbone_variant="MiT-B0",
        backbone_pretrained=False,
    )


@pytest.fixture(scope="module")
def all_heads_branch():
    """Single branch instantiation registering every legacy name — backbone is the cost-driver."""
    return _build_branch(list(_LEGACY_TO_NEW_CLASS))


@pytest.mark.parametrize("legacy_name,expected_cls", list(_LEGACY_TO_NEW_CLASS.items()))
def test_each_legacy_name_resolves_to_the_new_concrete_head(all_heads_branch, legacy_name, expected_cls):
    """Every legacy ``enabled_heads`` token maps onto the matching ``src/heads/`` class."""
    assert legacy_name in all_heads_branch.heads
    assert isinstance(all_heads_branch.heads[legacy_name], expected_cls)


def test_unknown_legacy_name_raises_keyerror_listing_valid_names():
    """Typos / bad config names must surface as a ``KeyError`` listing the valid tokens."""
    with pytest.raises(KeyError) as excinfo:
        _build_branch(["lane_dividers_v2"])
    msg = str(excinfo.value)
    # The error must name the bad token AND list at least one valid alternative so the
    # user knows what to type.
    assert "lane_dividers_v2" in msg
    assert "curbs" in msg
