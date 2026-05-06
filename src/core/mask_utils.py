"""Cross-branch utilities over binary / probability masks.

Lives in ``core`` because both branches (and fusion) want the same connected-component
primitive — keeping it module-private inside one branch's heads forced cross-module imports
of an underscored name (`branches.ground.heads.base._connected_components` was reused by
`branches.ground.heads.road_topology`). Promoting it here removes that smell and gives future
3D heads (aerial NMS, fusion overlap detection) a single place to import from.
"""
from __future__ import annotations

import numpy as np


def connected_components(binary_mask: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """Pure-numpy 4-connected component decomposition.

    Returns a list of ``(pixels, score)`` pairs where:
    - ``pixels`` is an ``int32`` array of shape ``(N, 2)`` — the ``(row, col)`` indices of
      every pixel in the component.
    - ``score`` is a placeholder ``1.0`` — the binary mask doesn't carry per-pixel
      confidence. Callers that have access to the underlying probability map should refine
      this themselves (e.g. ``prob_mask[rows, cols].mean()``).

    Iterative DFS so deeply-connected components don't blow the recursion limit.
    """
    h, w = binary_mask.shape
    out: list[tuple[np.ndarray, float]] = []
    visited = np.zeros_like(binary_mask, dtype=bool)
    stack: list[tuple[int, int]] = []
    for sr in range(h):
        for sc in range(w):
            if not binary_mask[sr, sc] or visited[sr, sc]:
                continue
            stack.append((sr, sc))
            comp_rows: list[int] = []
            comp_cols: list[int] = []
            while stack:
                r, c = stack.pop()
                if r < 0 or r >= h or c < 0 or c >= w or visited[r, c] or not binary_mask[r, c]:
                    continue
                visited[r, c] = True
                comp_rows.append(r)
                comp_cols.append(c)
                stack.append((r + 1, c))
                stack.append((r - 1, c))
                stack.append((r, c + 1))
                stack.append((r, c - 1))
            pixels = np.stack(
                [np.array(comp_rows, dtype=np.int32), np.array(comp_cols, dtype=np.int32)],
                axis=1,
            )
            out.append((pixels, 1.0))
    return out


__all__ = ["connected_components"]
