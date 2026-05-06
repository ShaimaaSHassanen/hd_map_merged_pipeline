"""Verify all branches + heads are registered on package import."""
from core.registry import registry


def test_all_branches_and_heads_registered():
    import branches  # noqa: F401  (triggers all decorator side-effects)

    branch_names = registry.branches()
    assert "ground_2_5d" in branch_names
    assert "aerial_3d" in branch_names

    head_names = registry.heads()
    expected_heads = {
        # Ground branch (detect-then-classify)
        "ground_2_5d:curbs",
        "ground_2_5d:marking_line_detector",
        "ground_2_5d:marking_line_classifier",
        "ground_2_5d:marking_polygon_detector",
        "ground_2_5d:marking_polygon_classifier",
        # Aerial branch
        "aerial_3d:traffic_sign",
        "aerial_3d:pole",
        "aerial_3d:construction",
    }
    missing = expected_heads - set(head_names)
    assert not missing, f"missing heads: {missing}"


def test_new_top_level_head_keys_registered():
    """PR-3b: the new ``head:<element_type>[:<class>]`` keys are registered alongside the legacy ones.

    PR-3c will retire the legacy ``ground_2_5d:*`` keys; this test pins the **current** state
    so that removal is a deliberate edit (not a silent regression). The two name spaces must
    resolve to **distinct** classes today — the legacy entry still points at
    ``branches/ground/heads/`` while the new entry points at ``src/heads/``.
    """
    import branches  # noqa: F401

    head_names = registry.heads()
    expected_new_keys = {
        "head:curb",
        "head:marking_line:detector",
        "head:marking_line:classifier",
        "head:marking_polygon:detector",
        "head:marking_polygon:classifier",
        "head:road_topology",
    }
    missing = expected_new_keys - set(head_names)
    assert not missing, f"missing new head keys: {missing}"


def test_legacy_and_new_head_keys_resolve_to_different_classes():
    """During the PR-3b → PR-3c transition, legacy + new keys coexist as separate classes.

    Pinned so PR-3c can safely delete the legacy keys: when the legacy entries disappear,
    this test fails loudly (signalling the cutover happened). At that point flip this test
    to assert the legacy keys are gone.
    """
    import branches  # noqa: F401

    pairs = [
        ("ground_2_5d:curbs", "head:curb"),
        ("ground_2_5d:marking_line_detector", "head:marking_line:detector"),
        ("ground_2_5d:marking_line_classifier", "head:marking_line:classifier"),
        ("ground_2_5d:marking_polygon_detector", "head:marking_polygon:detector"),
        ("ground_2_5d:marking_polygon_classifier", "head:marking_polygon:classifier"),
        ("ground_2_5d:road_topology", "head:road_topology"),
    ]
    for legacy_key, new_key in pairs:
        legacy_cls = registry.get_head(legacy_key)
        new_cls = registry.get_head(new_key)
        assert legacy_cls is not new_cls, (
            f"legacy and new keys must resolve to distinct classes during the PR-3b→PR-3c "
            f"transition: {legacy_key} and {new_key} both point at {legacy_cls!r}"
        )


def test_exporters_registered():
    import export  # noqa: F401
    exporters = registry.exporters()
    assert "lanelet2" in exporters
    assert "nds" in exporters
