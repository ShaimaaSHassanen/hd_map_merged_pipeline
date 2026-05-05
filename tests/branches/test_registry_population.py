"""Verify all 6 heads + 2 branches are registered on package import."""
from core.registry import registry


def test_all_branches_and_heads_registered():
    import branches  # noqa: F401  (triggers all decorator side-effects)

    branch_names = registry.branches()
    assert "ground_2_5d" in branch_names
    assert "aerial_3d" in branch_names

    head_names = registry.heads()
    expected_heads = {
        "ground_2_5d:lane_marking",
        "ground_2_5d:marking_attributes",
        "ground_2_5d:stop_line_zebra",
        "aerial_3d:traffic_sign",
        "aerial_3d:pole",
        "aerial_3d:construction",
    }
    missing = expected_heads - set(head_names)
    assert not missing, f"missing heads: {missing}"


def test_exporters_registered():
    import export  # noqa: F401
    exporters = registry.exporters()
    assert "lanelet2" in exporters
    assert "nds" in exporters
