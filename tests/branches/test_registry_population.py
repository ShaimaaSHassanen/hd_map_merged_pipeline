"""Verify all branches + heads are registered on package import."""
import pytest

from core.registry import registry


def test_all_branches_and_heads_registered():
    """Branches + the expected head registry contents."""
    import branches  # noqa: F401  (triggers all decorator side-effects)

    branch_names = registry.branches()
    assert "ground_2_5d" in branch_names
    assert "aerial_3d" in branch_names

    head_names = registry.heads()
    expected_heads = {
        # Ground-attending query-based heads (top-level ``src/heads/`` package).
        "head:curb",
        "head:marking_line",
        "head:marking_polygon",
        "head:road_topology",
        # Aerial-branch heads (still under ``src/branches/aerial/heads/``; Phase 1 will
        # migrate them to the ``head:<element_type>`` form).
        "aerial_3d:traffic_sign",
        "aerial_3d:pole",
        "aerial_3d:construction",
    }
    missing = expected_heads - set(head_names)
    assert not missing, f"missing heads: {missing}"


def test_split_detector_classifier_head_keys_are_retired():
    """Looking up the split detector + classifier registry keys must fail.

    Each ``MARKING_*`` element type now has a single registry key
    (``head:marking_line``, ``head:marking_polygon``) — one head emits both presence and
    per-class binary logits. The split keys would route to non-existent classes if a
    future change re-registered them, so this test is the cutover marker.
    """
    import branches  # noqa: F401

    retired_keys = {
        "head:marking_line:detector",
        "head:marking_line:classifier",
        "head:marking_polygon:detector",
        "head:marking_polygon:classifier",
    }
    head_names = set(registry.heads())
    leftover = retired_keys & head_names
    assert not leftover, f"split detector/classifier keys should be retired, found: {leftover}"
    for key in retired_keys:
        with pytest.raises(KeyError):
            registry.get_head(key)


def test_exporters_registered():
    import export  # noqa: F401
    exporters = registry.exporters()
    assert "lanelet2" in exporters
    assert "nds" in exporters
