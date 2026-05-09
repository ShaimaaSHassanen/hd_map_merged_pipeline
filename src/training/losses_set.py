"""Set-prediction losses for query-based detection heads.

Each head produces ``num_queries`` predictions per sample. After Hungarian matching
(:mod:`fusion.hungarian`) assigns each ground-truth element to its best-fitting query,
the loss combines:

- **Matched-presence**: matched queries should predict "element present".
- **Unmatched-presence**: unmatched queries should predict "no element". (Often the
  dominant term — most queries are unmatched in a typical sample.)
- **Geometry**: matched queries' predicted control points / vertices should match the GT.
  L1 loss in the sample's vehicle reference frame.
- **Per-class** (optional): matched queries should predict the GT element's class via
  binary cross-entropy on each class's independent logit. Unmatched queries are not
  supervised on classification (already disowned by the unmatched-presence term).

The unmatched-presence term is down-weighted (``unmatched_presence_weight``) because
unmatched queries vastly outnumber matched ones — without down-weighting the loss
gradient is dominated by "predict no-object" and the model never learns to fire.
"""
from __future__ import annotations

import torch
from torch.nn import functional as F

from fusion.hungarian import Match
from training.losses_perm import best_perm_gt, edge_direction_loss


def _binary_cross_entropy(logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
    """``F.binary_cross_entropy_with_logits`` with mean reduction. Returns a 0-D tensor."""
    return F.binary_cross_entropy_with_logits(logits, targets, reduction="mean")


def set_prediction_loss(
    pred_presence_logits: torch.Tensor,         # (B, N)
    pred_geometry: torch.Tensor,                # (B, N, K, 3)
    gt_geometry_per_sample: list[torch.Tensor], # B-list of (M_b, K, 3)
    matches: list[Match],
    *,
    weight_presence_matched: float = 1.0,
    weight_presence_unmatched: float = 0.1,
    weight_geometry: float = 5.0,
    weight_edge_direction: float = 0.5,
    pred_class_logits: dict[str, torch.Tensor] | None = None,
    gt_class_per_sample: list[list[dict[str, float]]] | None = None,
    weight_class: float = 1.0,
    geometry_kind: str = "polyline",
) -> dict[str, torch.Tensor]:
    """Per-batch set-prediction loss with named per-term breakdown.

    Returns a dict with keys ``presence_matched``, ``presence_unmatched``, ``geometry``,
    and (when classification is supervised) ``class``. Caller weights and sums them; the
    breakdown is preserved for TensorBoard logging.

    ``gt_class_per_sample[b][i]`` is a ``dict[class_name, 0.0 | 1.0]`` per GT element ``i``
    in sample ``b`` — independent per-class binary targets, no one-hot constraint.

    The function is device-aware: every term is computed on the same device as the
    predictions; matches must already be on that device (handled by
    :func:`hungarian_match_batch`).
    """
    B, N = pred_presence_logits.shape
    device = pred_presence_logits.device
    dtype = pred_presence_logits.dtype

    presence_pos_terms: list[torch.Tensor] = []
    presence_neg_terms: list[torch.Tensor] = []
    geometry_terms: list[torch.Tensor] = []
    edge_direction_terms: list[torch.Tensor] = []
    class_terms: list[torch.Tensor] = []

    for b in range(B):
        match = matches[b]
        unmatched_mask = torch.ones(N, dtype=torch.bool, device=device)
        if len(match) > 0:
            pred_idx = match.pred_indices
            gt_idx = match.gt_indices
            unmatched_mask[pred_idx] = False

            pres_pos = _binary_cross_entropy(
                pred_presence_logits[b, pred_idx],
                torch.ones(len(match), device=device, dtype=dtype),
            )
            presence_pos_terms.append(pres_pos)

            gt_geom = gt_geometry_per_sample[b].to(device=device, dtype=dtype)[gt_idx]  # (M_b, K, 3)
            pred_geom = pred_geometry[b, pred_idx]                                       # (M_b, K, 3)
            # Permutation-equivariant losses: align GT to the L1-best perm, then compute
            # both L1 and edge-direction against that aligned GT. Threading the SAME perm
            # through both losses prevents them from fighting each other (MapTR sec 3.3).
            gt_aligned = best_perm_gt(pred_geom, gt_geom, geometry_kind=geometry_kind)
            geometry_terms.append((pred_geom - gt_aligned).abs().mean())
            edge_direction_terms.append(
                edge_direction_loss(pred_geom, gt_aligned, geometry_kind=geometry_kind).mean()
            )

            if pred_class_logits is not None and gt_class_per_sample is not None:
                gt_classes_b = gt_class_per_sample[b]
                for class_name, logits in pred_class_logits.items():
                    targets = torch.tensor(
                        [gt_classes_b[int(i.item())].get(class_name, 0.0) for i in gt_idx],
                        device=device,
                        dtype=dtype,
                    )
                    class_terms.append(
                        _binary_cross_entropy(logits[b, pred_idx], targets)
                    )

        if unmatched_mask.any():
            presence_neg_terms.append(
                _binary_cross_entropy(
                    pred_presence_logits[b, unmatched_mask],
                    torch.zeros(int(unmatched_mask.sum().item()), device=device, dtype=dtype),
                )
            )

    out: dict[str, torch.Tensor] = {}
    out["presence_matched"] = (
        torch.stack(presence_pos_terms).mean()
        if presence_pos_terms
        else torch.zeros((), device=device, dtype=dtype)
    )
    out["presence_unmatched"] = (
        torch.stack(presence_neg_terms).mean()
        if presence_neg_terms
        else torch.zeros((), device=device, dtype=dtype)
    )
    out["geometry"] = (
        torch.stack(geometry_terms).mean()
        if geometry_terms
        else torch.zeros((), device=device, dtype=dtype)
    )
    out["edge_direction"] = (
        torch.stack(edge_direction_terms).mean()
        if edge_direction_terms
        else torch.zeros((), device=device, dtype=dtype)
    )
    if pred_class_logits is not None:
        out["class"] = (
            torch.stack(class_terms).mean()
            if class_terms
            else torch.zeros((), device=device, dtype=dtype)
        )

    out["total"] = (
        weight_presence_matched * out["presence_matched"]
        + weight_presence_unmatched * out["presence_unmatched"]
        + weight_geometry * out["geometry"]
        + weight_edge_direction * out["edge_direction"]
        + (weight_class * out["class"] if "class" in out else 0.0)
    )
    return out


__all__ = ["set_prediction_loss"]
