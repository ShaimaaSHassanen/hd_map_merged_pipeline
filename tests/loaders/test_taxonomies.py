"""Per-dataset HD-map taxonomy translation rules."""
from loaders.taxonomies import DEFAULT_TAXONOMY, HDMapTaxonomy
from loaders.taxonomies.three_dhd import THREE_DHD_TAXONOMY


def test_three_dhd_normalize_known_kinds():
    """3DHD on-disk class names map to canonical kinds."""
    assert THREE_DHD_TAXONOMY.normalize_kind("solid_line") == "solid"
    assert THREE_DHD_TAXONOMY.normalize_kind("dashed_line") == "dashed"
    assert THREE_DHD_TAXONOMY.normalize_kind("zebra_marking") == "pedestrian_crossing"
    assert THREE_DHD_TAXONOMY.normalize_kind("shaded_area_marking") == "chevron"


def test_three_dhd_passes_through_unmapped():
    """Unmapped strings (arrows, stop_line, curbs) pass through unchanged."""
    assert THREE_DHD_TAXONOMY.normalize_kind("stop_line") == "stop_line"
    assert THREE_DHD_TAXONOMY.normalize_kind("arrow_left") == "arrow_left"
    assert THREE_DHD_TAXONOMY.normalize_kind("high_curb") == "high_curb"
    assert THREE_DHD_TAXONOMY.normalize_kind("symbol") == "symbol"


def test_three_dhd_normalize_none_returns_none():
    """A missing on-disk class survives the round-trip as ``None``."""
    assert THREE_DHD_TAXONOMY.normalize_kind(None) is None


def test_three_dhd_polygon_to_line_kinds_membership():
    """Only ``stop_line`` is promoted from polygon to centerline polyline at parse time."""
    assert "stop_line" in THREE_DHD_TAXONOMY.polygon_to_line_kinds
    assert "pedestrian_crossing" not in THREE_DHD_TAXONOMY.polygon_to_line_kinds
    assert "chevron" not in THREE_DHD_TAXONOMY.polygon_to_line_kinds
    assert "arrow_left" not in THREE_DHD_TAXONOMY.polygon_to_line_kinds


def test_default_taxonomy_is_identity():
    """DEFAULT_TAXONOMY has empty kind_map and empty polygon_to_line_kinds (pass-through)."""
    assert DEFAULT_TAXONOMY.kind_map == {}
    assert len(DEFAULT_TAXONOMY.polygon_to_line_kinds) == 0
    # Anything in → same thing out.
    assert DEFAULT_TAXONOMY.normalize_kind("solid_line") == "solid_line"
    assert DEFAULT_TAXONOMY.normalize_kind("anything_else") == "anything_else"
    assert DEFAULT_TAXONOMY.normalize_kind(None) is None


def test_default_taxonomy_is_an_hdmap_taxonomy():
    """Sanity check — DEFAULT_TAXONOMY is an instance of HDMapTaxonomy."""
    assert isinstance(DEFAULT_TAXONOMY, HDMapTaxonomy)
