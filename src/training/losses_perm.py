"""Permutation-equivalent point losses for polylines and polygons (MapTR sec 3.3).

A polyline drawn (v0, v1, v2, v3) is the same physical element as one drawn
(v3, v2, v1, v0) — vertex order encodes only direction, not identity. A polygon's vertices
can be cyclically rotated and reflected without changing the underlying shape. Naive L1
loss penalizes the model for these equivalent re-parametrizations, slowing convergence and
in the worst case oscillating between equivalent assignments forever.

The fix (per MapTR): for each (predicted, ground-truth) pair, compute L1 over EVERY valid
permutation of the GT vertices and take the minimum. The model is then free to predict
either parametrization without artificial penalty.

Two helpers exposed:

- :func:`min_l1_polyline`: polylines — 2 permutations (forward, reverse).
- :func:`min_l1_polygon`: polygons — ``2 * K`` permutations (K cyclic rotations × {forward, reverse}).

Both broadcast on leading dims, returning a tensor with the leading shape of ``pred`` (i.e.
``pred.shape[:-2]``). Use them either pairwise during Hungarian cost computation or
per-matched-pair during the final loss.
"""
from __future__ import annotations

import torch


def _polyline_pair_l1s(pred: torch.Tensor, gt: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Return ``(forward_l1, reverse_l1)`` mean-L1 for the two polyline orientations.

    Single source of truth used by both :func:`min_l1_polyline` (which takes the min) and
    :func:`best_perm_gt_polyline` (which uses the comparison to pick the aligned GT).
    Extracting prevents the two consumers from drifting on the (mean axes, abs vs squared,
    etc.) details.
    """
    forward = (pred - gt).abs().mean(dim=(-2, -1))
    reverse = (pred - gt.flip(-2)).abs().mean(dim=(-2, -1))
    return forward, reverse


def min_l1_polyline(pred: torch.Tensor, gt: torch.Tensor) -> torch.Tensor:
    """Per-pair L1 between ``pred`` and ``gt`` polyline vertices, min over forward / reverse.

    Both inputs share trailing shape ``(K, 3)`` and broadcast on leading dims. Returns a
    tensor of shape ``broadcast(pred, gt)[..., :-2]`` carrying the minimum mean-L1 between
    ``pred`` and either ``gt`` or its reverse-along-K.

    Polyline equivalence: a polyline ``(v0, v1, ..., vK-1)`` and its reverse
    ``(vK-1, ..., v1, v0)`` represent the same physical element. The loss must be invariant
    under that reflection.
    """
    forward, reverse = _polyline_pair_l1s(pred, gt)
    return torch.minimum(forward, reverse)


def polygon_permutation_indices(num_points: int, device: torch.device | None = None) -> torch.Tensor:
    """Return ``(2K, K)`` index tensor enumerating every polygon-equivalent permutation.

    For a polygon of ``K`` vertices: ``K`` cyclic rotations of the forward order plus ``K``
    cyclic rotations of the reversed order. Used by :func:`min_l1_polygon`; exposed here so
    callers can cache it (the table is independent of the data and only depends on ``K``).
    """
    if num_points < 3:
        raise ValueError(f"polygon must have at least 3 vertices; got K={num_points}")
    base = torch.arange(num_points, device=device)
    perms = []
    for i in range(num_points):
        perms.append((base + i) % num_points)               # forward rotation by i
    rev_base = base.flip(0)
    for i in range(num_points):
        perms.append(rev_base[(base + i) % num_points])     # reverse rotation by i
    return torch.stack(perms, dim=0)                        # (2K, K)


def _polygon_perm_diffs(
    pred: torch.Tensor, gt: torch.Tensor,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Return ``(gt_permuted, diffs)`` for every polygon-equivalent permutation of ``gt``.

    Single source of truth for the permutation expansion used by both :func:`min_l1_polygon`
    (which takes ``diffs.min``) and :func:`best_perm_gt_polygon` (which takes ``diffs.argmin``
    and gathers from ``gt_permuted``). Extracting keeps the (perm-table indexing, broadcast
    shape, mean axes) details synchronized between the two consumers.

    - ``gt_permuted``: ``(..., 2K, K, 3)`` — every cyclic rotation × reflection of ``gt``.
    - ``diffs``: ``(..., 2K)`` — mean-L1 distance from ``pred`` to each permutation.
    """
    K = pred.shape[-2]
    perms = polygon_permutation_indices(K, device=gt.device)         # (2K, K)
    gt_permuted = gt[..., perms, :]                                   # (..., 2K, K, 3)
    pred_expanded = pred.unsqueeze(-3)                                # (..., 1, K, 3)
    diffs = (pred_expanded - gt_permuted).abs().mean(dim=(-2, -1))    # (..., 2K)
    return gt_permuted, diffs


def min_l1_polygon(pred: torch.Tensor, gt: torch.Tensor) -> torch.Tensor:
    """Per-pair L1 between ``pred`` and ``gt`` polygon vertices, min over all valid permutations.

    Both inputs share trailing shape ``(K, 3)`` and broadcast on leading dims. Returns a
    tensor of shape ``broadcast(pred, gt)[..., :-2]`` carrying the minimum mean-L1 across
    every cyclic rotation of ``gt`` (forward + reversed). Cost is ``O(2 * K)`` per pair, all
    vectorized.

    Polygon equivalence: vertices ``(v0, v1, ..., vK-1)`` are the same shape as
    ``(v_i, v_{i+1}, ..., v_{i-1})`` (any cyclic rotation) and the same as the reversed
    sequence under any rotation.
    """
    _, diffs = _polygon_perm_diffs(pred, gt)
    return diffs.min(dim=-1).values


def min_l1_perm_equivariant(
    pred: torch.Tensor,
    gt: torch.Tensor,
    *,
    geometry_kind: str,
) -> torch.Tensor:
    """Dispatch to :func:`min_l1_polyline` or :func:`min_l1_polygon` by kind string.

    ``geometry_kind`` is one of ``"polyline"`` or ``"polygon"``. Any other value raises
    ``ValueError``. This is the entry point used by the loss + matching code so callers
    don't have to import the per-kind helpers directly.
    """
    if geometry_kind == "polyline":
        return min_l1_polyline(pred, gt)
    if geometry_kind == "polygon":
        return min_l1_polygon(pred, gt)
    raise ValueError(
        f"geometry_kind must be 'polyline' or 'polygon'; got {geometry_kind!r}"
    )


def best_perm_gt_polyline(pred: torch.Tensor, gt: torch.Tensor) -> torch.Tensor:
    """Return GT polyline aligned to ``pred`` — either as-is or reversed, whichever has lower L1.

    Same shape as ``gt``. Used to thread ONE consistently-oriented GT through both the L1
    loss and the edge-direction loss so they're scoring the same parametrization (MapTR
    sec 3.3 — both losses use the bipartite-matched orientation, not independent best fits).
    """
    forward, reverse = _polyline_pair_l1s(pred, gt)
    use_reverse = (reverse < forward).unsqueeze(-1).unsqueeze(-1).expand_as(gt)
    return torch.where(use_reverse, gt.flip(-2), gt)


def best_perm_gt_polygon(pred: torch.Tensor, gt: torch.Tensor) -> torch.Tensor:
    """Return GT polygon cyclically rotated / reflected to minimize L1 with ``pred``.

    Same shape as ``gt``. Selects the L1-best of the ``2K`` polygon-equivalent permutations.
    """
    K = pred.shape[-2]
    gt_permuted, diffs = _polygon_perm_diffs(pred, gt)
    best_idx = diffs.argmin(dim=-1)
    best_idx_e = best_idx.unsqueeze(-1).unsqueeze(-1).unsqueeze(-1).expand(*best_idx.shape, 1, K, 3)
    return gt_permuted.gather(-3, best_idx_e).squeeze(-3)


def best_perm_gt(
    pred: torch.Tensor,
    gt: torch.Tensor,
    *,
    geometry_kind: str,
) -> torch.Tensor:
    """Dispatch to :func:`best_perm_gt_polyline` or :func:`best_perm_gt_polygon`."""
    if geometry_kind == "polyline":
        return best_perm_gt_polyline(pred, gt)
    if geometry_kind == "polygon":
        return best_perm_gt_polygon(pred, gt)
    raise ValueError(
        f"geometry_kind must be 'polyline' or 'polygon'; got {geometry_kind!r}"
    )


def edge_direction_loss(
    pred: torch.Tensor,
    gt_aligned: torch.Tensor,
    *,
    geometry_kind: str,
) -> torch.Tensor:
    """Cosine-based edge-direction loss between predicted and (aligned) GT edges.

    For polylines: ``K-1`` segments (consecutive vertex pairs). For polygons: ``K`` segments
    (including the closing edge ``v[K-1] → v[0]``). Returns ``1 - mean(cos)`` over the edges,
    averaged over leading dims; range ``[0, 2]``, lower is better.

    ``gt_aligned`` must already be permuted to match ``pred``'s orientation — typically via
    :func:`best_perm_gt`. Otherwise a polyline drawn in the opposite direction would fight
    the L1 loss against the edge-direction loss.
    """
    if geometry_kind == "polygon":
        pred_closed = torch.cat([pred, pred[..., :1, :]], dim=-2)
        gt_closed = torch.cat([gt_aligned, gt_aligned[..., :1, :]], dim=-2)
        pred_edges = pred_closed[..., 1:, :] - pred_closed[..., :-1, :]
        gt_edges = gt_closed[..., 1:, :] - gt_closed[..., :-1, :]
    elif geometry_kind == "polyline":
        pred_edges = pred[..., 1:, :] - pred[..., :-1, :]
        gt_edges = gt_aligned[..., 1:, :] - gt_aligned[..., :-1, :]
    else:
        raise ValueError(
            f"geometry_kind must be 'polyline' or 'polygon'; got {geometry_kind!r}"
        )
    pred_unit = pred_edges / pred_edges.norm(dim=-1, keepdim=True).clamp(min=1e-8)
    gt_unit = gt_edges / gt_edges.norm(dim=-1, keepdim=True).clamp(min=1e-8)
    cos_sim = (pred_unit * gt_unit).sum(dim=-1)
    return (1.0 - cos_sim).mean(dim=-1)


__all__ = [
    "best_perm_gt",
    "best_perm_gt_polygon",
    "best_perm_gt_polyline",
    "edge_direction_loss",
    "min_l1_perm_equivariant",
    "min_l1_polygon",
    "min_l1_polyline",
    "polygon_permutation_indices",
]
