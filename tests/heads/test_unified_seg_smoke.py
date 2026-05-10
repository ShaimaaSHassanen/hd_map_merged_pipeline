"""Smoke test for ``UnifiedSegHead`` — Stage 1 of the segmentation fallback.

Pins:
- The head registers under ``head:bev_unified_seg`` and instantiates from the YAML.
- Construction wires the SegFormer model + the per-class kind dispatch table.
- Post-processing primitives (skeletonize, contour) are importable + roundtrip on a
  synthetic mask.
- ``forward_inference`` produces a list of `MapElement` (possibly empty) without crashing
  on a sample with a synthetic BEV image.
- ``compute_loss`` produces a finite scalar with grad on a 1-sample batch.

The lane-topology relation extraction (Stage 2) and full rasterization-roundtrip tests
(Stage 3) live in separate test files added in those stages.

Marked ``slow`` because instantiating the SegFormer model downloads ~15 MB of ImageNet
weights from HuggingFace on first run.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from _fixtures import empty_pc, pose
from core.element import MapElement
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from data.sample import Sample
from heads._seg_postprocess import (
    contour_to_polygons,
    pixel_polyline_to_vrf,
    skeletonize_to_polylines,
)


# ─── Post-processing primitives ────────────────────────────────────────────


def test_skeletonize_to_polylines_handles_horizontal_line():
    """A horizontal 1-pixel-thick line in the mask → one polyline with the right endpoints."""
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[32, 10:50] = 1                       # horizontal line at y=32
    polylines = skeletonize_to_polylines(mask, min_length_px=5, simplify_tolerance_px=0.5)
    assert len(polylines) == 1
    pl = polylines[0]
    # Endpoints should be roughly (10, 32) and (49, 32). Order can be either.
    xs = sorted([pl[0, 0], pl[-1, 0]])
    assert xs[0] <= 11 and xs[1] >= 48
    assert all(abs(p[1] - 32) <= 1 for p in pl)


def test_skeletonize_to_polylines_filters_short_blobs():
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[10, 5:8] = 1                         # 3-pixel blob — below min_length_px=5
    assert skeletonize_to_polylines(mask, min_length_px=5) == []


def test_skeletonize_to_polylines_empty_mask_returns_empty():
    assert skeletonize_to_polylines(np.zeros((32, 32), dtype=np.uint8)) == []


def test_skeletonize_split_branches_separates_y_junction():
    """A Y-junction skeleton emits **one** polyline without ``split_branches`` (the greedy
    walk follows whichever branch comes first and stops at the junction) but **three**
    after splitting at the branch point.

    The aggregator passes ``split_branches=True`` so junction topology survives across
    tile boundaries; the per-sample head leaves it ``False`` because per-frame junctions
    are typically too small to be visible at sample scale. This regression test fixes
    the contract so a future refactor can't silently flip the default and merge every
    junction back into one polyline.
    """
    # Build a Y-shaped 1-pixel-wide skeleton: a vertical stem at x=32 (rows 10..32) plus two
    # diagonal branches splaying out from row 32 — one to the upper-right, one to the
    # upper-left.
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[10:33, 32] = 1                                 # vertical stem
    for k in range(20):                                 # right branch
        mask[32 + k, 32 + k] = 1
    for k in range(20):                                 # left branch
        mask[32 + k, 32 - k] = 1

    without_split = skeletonize_to_polylines(mask, min_length_px=3, simplify_tolerance_px=0.5)
    with_split = skeletonize_to_polylines(mask, min_length_px=3, simplify_tolerance_px=0.5, split_branches=True)

    # Without splitting the entire Y connects via the junction → one component.
    assert len(without_split) == 1, (
        f"expected 1 component without split_branches, got {len(without_split)}"
    )
    # Splitting removes the > 2-neighbour pixel(s) at the junction → three components
    # (stem + two branches).
    assert len(with_split) >= 3, (
        f"expected ≥ 3 components after split_branches=True, got {len(with_split)}"
    )


def test_contour_to_polygons_handles_filled_square():
    """A 20×20 filled square → one polygon contour."""
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[20:40, 20:40] = 1
    polys = contour_to_polygons(mask, min_area_px=20, simplify_tolerance_px=1.0)
    assert len(polys) == 1
    # Square should approximate to ~4 vertices after simplification.
    assert 4 <= polys[0].shape[0] <= 6


def test_contour_to_polygons_filters_small_blobs():
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[10:13, 10:13] = 1                    # 3×3 blob = 9 pixels < min_area=20
    assert contour_to_polygons(mask, min_area_px=20) == []


def test_class_to_kind_uses_3dhd_taxonomy_curb_names():
    """Pin the curb-naming alignment with the 3DHD taxonomy.

    Pre-fix, ``CLASS_TO_KIND`` named the curb classes ``curb_high``/``curb_low`` but the
    3DHD loader emits GT with ``attributes.kind`` set to ``high_curb``/``low_curb`` (see
    :mod:`loaders.taxonomies.three_dhd`). The mismatch silently dropped every curb GT
    in :meth:`UnifiedSegHead._rasterize_multiclass_gt` AND bucketed predictions and GT
    under different keys in the per-class metric — F1 = 0 on every curb evaluation
    despite predictions and GT both being present.

    A future rename on either side without updating the other would re-introduce the
    same bug. This test fails loudly the moment it does.
    """
    from heads.unified_seg import CLASS_TO_KIND, _KIND_TO_ELEMENT_TYPE
    from loaders.taxonomies.three_dhd import THREE_DHD_TAXONOMY

    # The two 3DHD curb classes — pass through the kind_map unchanged (not listed in it).
    expected_curb_kinds = {"high_curb", "low_curb"}
    for k in expected_curb_kinds:
        normalized = THREE_DHD_TAXONOMY.normalize_kind(k)
        assert normalized == k, f"3DHD taxonomy must pass {k!r} through unchanged"
        assert k in CLASS_TO_KIND, f"unified-seg CLASS_TO_KIND missing 3DHD-canonical {k!r}"
        assert k in _KIND_TO_ELEMENT_TYPE, f"unified-seg _KIND_TO_ELEMENT_TYPE missing {k!r}"
    # The reversed-spelling (regression-vector) keys must NOT appear — that was the bug.
    assert "curb_high" not in CLASS_TO_KIND, "regression: curb_high must not be in CLASS_TO_KIND"
    assert "curb_low" not in CLASS_TO_KIND, "regression: curb_low must not be in CLASS_TO_KIND"


def test_rasterize_multiclass_gt_warns_once_per_unknown_kind(caplog):
    """Pin: a GT element with a kind not in ``CLASS_TO_KIND`` triggers a one-shot warning.

    Pre-fix the rasterizer silently dropped these (CLAUDE.md rule 8: root-cause fixes —
    the silent drop is what let the curb naming bug live for a long time). Post-fix the
    warning shows up on first occurrence so future taxonomy / head drift surfaces
    immediately on the first val pass.
    """
    from heads.unified_seg import UnifiedSegHead

    head = UnifiedSegHead(backbone_variant="MiT-B0")
    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((1024, 1024, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "definitely_not_a_known_class"},
            ),
            # Same kind again — should NOT log a second warning.
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.array([[2.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "definitely_not_a_known_class"},
            ),
        ],
    )
    with caplog.at_level("WARNING", logger="heads.unified_seg"):
        head._rasterize_multiclass_gt([sample])
    matching = [r for r in caplog.records if "definitely_not_a_known_class" in r.message]
    assert len(matching) == 1, f"expected 1 warning, got {len(matching)}: {[r.message for r in matching]}"


def test_rasterize_multiclass_gt_silently_skips_out_of_scope_element_types(caplog):
    """Pin: GT elements whose ``element_type`` isn't in the head's ``output_element_types``
    are silently dropped without a warning.

    Without this guard, a 3DHD sample carrying aerial GT (TRAFFIC_SIGN, POLE,
    CONSTRUCTION_*, etc.) floods the val log with "GT kind 'pole' is not in
    CLASS_TO_KIND" warnings on every batch — those kinds aren't this head's job, so
    the warning would be noise. The warning stays useful for *ground-element* kinds
    the head should predict but can't (taxonomy drift).
    """
    from heads.unified_seg import UnifiedSegHead

    head = UnifiedSegHead(backbone_variant="MiT-B0")
    sample = Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((1024, 1024, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.POLE,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 5.0]], dtype=np.float64)),
                attributes={"kind": "pole"},
            ),
            MapElement(
                element_type=ElementType.TRAFFIC_SIGN,
                geometry=Polyline3D(points=np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 3.0]], dtype=np.float64)),
                attributes={"kind": "traffic_sign"},
            ),
        ],
    )
    with caplog.at_level("WARNING", logger="heads.unified_seg"):
        head._rasterize_multiclass_gt([sample])
    matching = [r for r in caplog.records if "is not in CLASS_TO_KIND" in r.message]
    assert matching == [], (
        f"out-of-scope aerial element types must NOT trigger the warning; got: "
        f"{[r.message for r in matching]}"
    )


def test_contour_to_polygons_filters_degenerate_polygons_after_simplification():
    """Pin: a thin line-shaped blob whose simplification collapses to < 3 unique vertices
    is filtered out, not emitted as a degenerate polygon.

    Pre-fix the head emitted such polygons and ``shapely.geometry.Polygon`` raised
    ``ValueError: A linearring requires at least 4 coordinates`` downstream in the
    validation IoU loop, killing the whole training run mid-epoch. Post-fix the source
    drops the polygon.

    The test mask is a long thin strip — large enough to clear ``min_area_px`` but
    geometrically a line, so high ``simplify_tolerance_px`` collapses it to 1-2
    vertices.
    """
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[30:32, 5:55] = 1                     # 2×50 strip — area 100, but a degenerate "polygon"
    polys = contour_to_polygons(mask, min_area_px=20, simplify_tolerance_px=10.0)
    for poly in polys:
        assert poly.shape[0] >= 3, f"emitted degenerate polygon with {poly.shape[0]} vertices"


def test_pixel_polyline_to_vrf_inverts_vrf_to_pixel():
    """Round-trip a known VRF point: vrf_to_pixel → pixel_polyline_to_vrf → original."""
    from loaders.bev_image import vrf_to_pixel

    vrf_in = np.array([[5.0, -3.0]])           # (N, 2) VRF xy
    px = vrf_to_pixel(vrf_in)                   # (N, 2) pixel
    vrf_out = pixel_polyline_to_vrf(px)         # (N, 3) VRF xyz
    assert vrf_out.shape == (1, 3)
    assert np.allclose(vrf_out[0, :2], vrf_in[0])
    assert vrf_out[0, 2] == 0.0                 # z=0 by construction


# ─── Head construction + forward smoke ─────────────────────────────────────


def _gt_sample() -> Sample:
    """Sample with a few GT elements within the BEV crop."""
    return Sample(
        sample_pose=pose(),
        point_cloud=empty_pc(),
        voxel_grid=None,
        bev_image=np.zeros((1024, 1024, 3), dtype=np.uint8),
        gt_elements=[
            MapElement(
                element_type=ElementType.CURB,
                geometry=Polyline3D(points=np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]], dtype=np.float64)),
                attributes={"kind": "curb_high"},
            ),
            MapElement(
                element_type=ElementType.MARKING_POLYGON,
                geometry=Polygon3D(points=np.array(
                    [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]],
                    dtype=np.float64,
                )),
                attributes={"kind": "pedestrian_crossing"},
            ),
        ],
    )


@pytest.fixture(scope="module")
def unified_head():
    """Construct the UnifiedSegHead once per module run — model download is slow."""
    pytest.importorskip("transformers")
    from heads.unified_seg import UnifiedSegHead
    head = UnifiedSegHead(backbone_variant="MiT-B0")
    head.eval()
    return head


def test_unified_seg_registers_in_head_registry():
    pytest.importorskip("transformers")
    import heads.unified_seg  # noqa: F401  (registry side-effect)
    from core.registry import registry

    HeadCls = registry.get_head("head:bev_unified_seg")
    assert HeadCls.__name__ == "UnifiedSegHead"


def test_unified_seg_class_to_kind_table_covers_all_classes(unified_head):
    """Every class declared in `UnifiedSegHead.classes` has a kind dispatch entry."""
    from heads.unified_seg import CLASS_TO_KIND

    assert set(unified_head.classes) == set(CLASS_TO_KIND.keys())
    assert all(kind in {"polyline", "polygon"} for kind in CLASS_TO_KIND.values())


def test_unified_seg_compute_loss_returns_finite_scalar_with_grad(unified_head):
    """compute_loss runs end-to-end, returns finite + grad-bearing scalar."""
    sample = _gt_sample()
    # Trainer normally passes features_per_branch with the ground branch's encoder
    # output; UnifiedSegHead ignores it (owns its own encoder) but accepts the kwarg.
    loss = unified_head.compute_loss({"ground": torch.zeros(1)}, [sample])
    assert torch.isfinite(loss)
    assert loss.requires_grad


def test_unified_seg_forward_inference_returns_list_of_map_elements(unified_head):
    """forward_inference produces a (possibly empty) list without crashing on a blank BEV."""
    sample = _gt_sample()
    elements = unified_head.forward_inference({"ground": torch.zeros(1)}, sample)
    assert isinstance(elements, list)
    assert all(isinstance(e, MapElement) for e in elements)


def test_unified_seg_forward_dense_returns_per_class_unit_range_arrays(unified_head):
    """``forward_dense`` is the aggregator's entry point — pin the schema it returns.

    The aggregator iterates ``masks_per_class[class]`` and splats each into a UTM tile
    raster, so the dict must (a) be keyed by class name, (b) cover every class in the
    head's ``classes`` list, (c) produce ``(BEV_SIZE_PX, BEV_SIZE_PX)`` arrays, and
    (d) be in ``[0, 1]`` (sigmoid output — the accumulator's ``np.maximum`` semantics
    assume probability-like values).
    """
    from loaders.bev_image import BEV_SIZE_PX

    sample = _gt_sample()
    masks = unified_head.forward_dense({"ground": torch.zeros(1)}, sample)
    assert isinstance(masks, dict)
    assert set(masks.keys()) == set(unified_head.classes)
    for cls, mask in masks.items():
        assert isinstance(mask, np.ndarray), f"class {cls!r} mask is {type(mask).__name__}"
        assert mask.shape == (BEV_SIZE_PX, BEV_SIZE_PX), (
            f"class {cls!r} mask shape {mask.shape} != ({BEV_SIZE_PX}, {BEV_SIZE_PX})"
        )
        assert mask.dtype.kind == "f", f"class {cls!r} mask dtype {mask.dtype} is not float"
        assert mask.min() >= 0.0 and mask.max() <= 1.0, (
            f"class {cls!r} mask values out of [0, 1]: min={mask.min()} max={mask.max()}"
        )
