"""Hungarian (linear-sum-assignment) matching for query-based detection heads.

Each head's :meth:`compute_loss` produces a fixed number of query predictions per sample.
The supervision target is a variable-length list of ground-truth elements. To compute a
loss we need a one-to-one assignment: each ground-truth element gets matched to its
best-fitting query, and unmatched queries are supervised to predict "no element".

The cost between a predicted query and a ground-truth element combines:

- **Geometry cost** — mean L1 distance between predicted control points and the GT control
  points (in the sample's vehicle reference frame).
- **Presence cost** — negative of the predicted presence probability. Queries the model is
  confident about are preferred matches.
- **Class cost** (optional, used by per-class heads) — negative log-prob that the predicted
  query belongs to the GT element's class. Independent per-class binary heads contribute
  one term per active class.

:func:`hungarian_match_batch` iterates the batch and runs
:func:`scipy.optimize.linear_sum_assignment` per sample on the (N, M) cost matrix. Runs on
CPU (the matching algorithm is non-differentiable so this is the right place for it); the
match indices come back as ``LongTensor`` ready to gather predictions for loss.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
from scipy.optimize import linear_sum_assignment


@dataclass
class Match:
    """Per-sample matched (predicted_query_index, gt_element_index) pairs.

    Both tensors are 1-D ``LongTensor``s of identical length. Length equals
    ``min(num_queries, num_gt_elements_in_sample)``. Empty when the sample has no GT.
    """

    pred_indices: torch.Tensor
    gt_indices: torch.Tensor

    def __len__(self) -> int:
        return int(self.pred_indices.shape[0])


def _l1_geometry_cost(
    pred_geometry: torch.Tensor,           # (N, K, 3)
    gt_geometry: torch.Tensor,             # (M, K, 3)
    *,
    geometry_kind: str = "polyline",
) -> torch.Tensor:
    """Pairwise permutation-equivariant L1 cost ``(N, M)``.

    For polylines, takes the minimum L1 over (forward, reverse) GT orderings; for polygons,
    takes the minimum over every cyclic rotation × reflection. Without this, a polyline's
    parametrization direction artificially perturbs Hungarian matching costs, causing
    matching instability across iterations (the very pathology DN-DETR was designed to
    address with denoising; this helper addresses one of its sources directly).
    """
    from training.losses_perm import min_l1_perm_equivariant

    pred_e = pred_geometry.unsqueeze(1)    # (N, 1, K, 3)
    gt_e = gt_geometry.unsqueeze(0)        # (1, M, K, 3)
    return min_l1_perm_equivariant(pred_e, gt_e, geometry_kind=geometry_kind)  # (N, M)


def hungarian_match_batch(
    pred_geometry: torch.Tensor,            # (B, N, K, 3) — predicted control points
    pred_presence_logits: torch.Tensor,     # (B, N) — pre-sigmoid presence logits
    gt_geometry_per_sample: list[torch.Tensor],   # B-list of (M_b, K, 3) — GT control points
    *,
    weight_geometry: float = 1.0,
    weight_presence: float = 1.0,
    geometry_kind: str = "polyline",
) -> list[Match]:
    """Batched Hungarian assignment of predicted queries to ground-truth elements.

    Returns one :class:`Match` per sample. Samples with no GT yield an empty match.
    Cost computation runs on the same device as the predictions; ``linear_sum_assignment``
    runs on CPU and the indices are placed back on the predictions' device.

    ``geometry_kind`` controls the geometry-cost computation (polyline → forward / reverse
    equivalence; polygon → all cyclic-rotation × reflection equivalences). Default
    ``"polyline"`` matches the historical behavior for non-polygon heads; polygon heads
    must pass ``"polygon"`` to get the right equivalence class.
    """
    if pred_geometry.shape[0] != pred_presence_logits.shape[0] != len(gt_geometry_per_sample):
        raise ValueError(
            "batch size mismatch: pred_geometry, pred_presence_logits, gt_geometry_per_sample "
            "must all have the same leading dimension"
        )
    device = pred_geometry.device
    pred_presence = torch.sigmoid(pred_presence_logits)
    matches: list[Match] = []
    for b in range(pred_geometry.shape[0]):
        gt = gt_geometry_per_sample[b]
        if gt.shape[0] == 0:
            matches.append(
                Match(
                    pred_indices=torch.empty(0, dtype=torch.long, device=device),
                    gt_indices=torch.empty(0, dtype=torch.long, device=device),
                )
            )
            continue
        pred_geom_b = pred_geometry[b]  # (N, K, 3)
        gt = gt.to(pred_geom_b.device, dtype=pred_geom_b.dtype)
        cost_geom = _l1_geometry_cost(pred_geom_b, gt, geometry_kind=geometry_kind)  # (N, M)
        cost_pres = (1.0 - pred_presence[b]).unsqueeze(-1).expand_as(cost_geom)  # (N, M)
        cost = weight_geometry * cost_geom + weight_presence * cost_pres
        cost_np = cost.detach().cpu().numpy()
        rows_np, cols_np = linear_sum_assignment(cost_np)
        matches.append(
            Match(
                pred_indices=torch.from_numpy(np.asarray(rows_np)).to(device=device, dtype=torch.long),
                gt_indices=torch.from_numpy(np.asarray(cols_np)).to(device=device, dtype=torch.long),
            )
        )
    return matches


__all__ = ["Match", "hungarian_match_batch"]
