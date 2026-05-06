"""Verify all branches + heads are registered on package import."""
import pytest

from core.registry import registry


def test_all_branches_and_heads_registered():
    """Branches + the post-PR-3c expected head registry contents."""
    import branches  # noqa: F401  (triggers all decorator side-effects)

    branch_names = registry.branches()
    assert "ground_2_5d" in branch_names
    assert "aerial_3d" in branch_names

    head_names = registry.heads()
    expected_heads = {
        # Ground-attending heads (top-level ``src/heads/`` package, ``QueryHead`` subclasses).
        "head:curb",
        "head:marking_line:detector",
        "head:marking_line:classifier",
        "head:marking_polygon:detector",
        "head:marking_polygon:classifier",
        "head:road_topology",
        # Aerial-branch heads (legacy keys, still under ``src/branches/aerial/heads/``;
        # Phase 4 migrates them to the new ``head:<element_type>:<class>`` form).
        "aerial_3d:traffic_sign",
        "aerial_3d:pole",
        "aerial_3d:construction",
    }
    missing = expected_heads - set(head_names)
    assert not missing, f"missing heads: {missing}"


def test_legacy_ground_head_keys_are_retired():
    """PR-3c retired the legacy ``ground_2_5d:*`` head keys (and their classes under
    ``branches/ground/heads/``). Looking them up now must fail.

    This is the cutover marker: if a future change re-registers a legacy key (e.g. by
    accidentally restoring the old directory), the test fails loudly.
    """
    import branches  # noqa: F401

    legacy_keys = {
        "ground_2_5d:curbs",
        "ground_2_5d:marking_line_detector",
        "ground_2_5d:marking_line_classifier",
        "ground_2_5d:marking_polygon_detector",
        "ground_2_5d:marking_polygon_classifier",
        "ground_2_5d:road_topology",
    }
    head_names = set(registry.heads())
    leftover = legacy_keys & head_names
    assert not leftover, f"legacy ground head keys should be retired, found: {leftover}"
    for legacy_key in legacy_keys:
        with pytest.raises(KeyError):
            registry.get_head(legacy_key)


def test_exporters_registered():
    import export  # noqa: F401
    exporters = registry.exporters()
    assert "lanelet2" in exporters
    assert "nds" in exporters
