"""Direct unit tests for ``core.mask_utils.connected_components``.

The function is exercised indirectly by every test that runs ``elements_from_mask`` /
``road_topology.forward_inference``, but a direct test makes the contract explicit
(component decomposition under 4-connectivity, score placeholder).
"""
from __future__ import annotations

import numpy as np

from core.mask_utils import connected_components


def test_two_disjoint_components_yield_correct_pixel_sets():
    """Two disjoint 4-connected blobs → two entries with the right pixel sets + score=1.0."""
    mask = np.zeros((10, 10), dtype=bool)
    mask[0:2, 0:2] = True  # 2x2 in the top-left.
    mask[4:7, 8] = True  # 3x1 column on the right.

    comps = connected_components(mask)
    assert len(comps) == 2
    sizes = sorted(len(pixels) for pixels, _ in comps)
    assert sizes == [3, 4]

    pixel_sets = {tuple(sorted(map(tuple, pixels.tolist()))) for pixels, _ in comps}
    assert ((0, 0), (0, 1), (1, 0), (1, 1)) in pixel_sets
    assert ((4, 8), (5, 8), (6, 8)) in pixel_sets

    for _, score in comps:
        assert score == 1.0  # placeholder; callers refine from the underlying prob mask


def test_diagonal_pixels_are_separate_components():
    """4-connectivity (not 8) — diagonally-touching pixels stay separate. Empty mask → []."""
    mask = np.zeros((3, 3), dtype=bool)
    mask[0, 0] = True
    mask[1, 1] = True
    mask[2, 2] = True
    assert len(connected_components(mask)) == 3
    assert connected_components(np.zeros((5, 5), dtype=bool)) == []
