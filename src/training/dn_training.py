"""DN-DETR-style denoising training for query-based heads (sec 4.3-4.5 of arXiv:2203.01305).

The slow-convergence pathology of DETR comes from bipartite-matching instability — the same
prediction gets assigned to different GT across iterations, producing inconsistent gradient
signal. DN-DETR's fix: at training time, append extra "denoising queries" derived from
**noised GT** to the regular matching queries. The denoising queries bypass Hungarian
matching (each is one-to-one tied to its source GT) and are trained to **reconstruct the
original GT** from the noised version. The decoder gets a stable supervision signal early,
which propagates back to the matching path.

This module provides three independent helpers used by :class:`heads.QueryHead`:

- :func:`build_dn_queries`: per-batch noised-GT query construction with padding to a fixed
  ``max_M`` so the dn part has the same shape across the batch.
- :func:`build_dn_attn_mask`: the static ``(N+P*max_M, N+P*max_M)`` self-attention mask that
  prevents matching queries from seeing denoising queries (preventing GT leakage into the
  matching path).
- :func:`dn_reconstruction_loss`: reconstruction loss on the denoising part — L1 on
  geometry + presence BCE on the "all dn slots are real GT" target. Skipped on padded slots.

**Stripped at inference**: caller checks ``self.training`` before invoking any of these.
The matching path is unchanged; DN is purely a training-time auxiliary supervision.

**Adaptation for our heads**: DN-DETR was designed for boxes (center + width-height noise).
Our heads emit polylines / polygons. We adapt:

- *Anchor noise*: per-element centroid in normalized BEV space, shifted by Gaussian noise.
  This is the only noise applied — the denoising query carries a noised positional encoding
  but its content is a learnable embedding shared across slots.
- *Reconstruction target*: the original (un-noised) polyline / polygon vertices in VRF.

Centroid-based noise is the cleanest fit for the geometry decoder (which directly outputs
vertex coordinates, not box parameters). AABB-bracket noise (DN-DETR's exact `(x, y, w, h)`
center-shift + scale) is a possible follow-up if first-cut convergence is unsatisfactory.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
from torch.nn import functional as F

from training.losses_perm import min_l1_perm_equivariant


@dataclass
class DNConfig:
    """DN-DETR training-time settings bundled for cleaner head ``__init__`` signatures.

    All knobs default to a sensible "DN off" baseline (``enabled=False``); enable per-head
    via the YAML config block ``kwargs.dn`` (parsed in ``training.setup`` — config-keeper
    handles the schema). Other defaults match DN-DETR sec 5.6 + practical adaptations for
    polyline / polygon outputs (no boxes, so noise is centroid-shift + per-vertex jitter).
    """

    enabled: bool = False
    groups: int = 1
    max_M: int = 20
    noise_scale_pos: float = 0.4
    loss_weight: float = 1.0


@dataclass
class DNBatch:
    """Batched denoising-query payload returned by :func:`build_dn_queries`.

    All tensors share the leading shape ``(B, P*max_M)`` (or ``(B, P*max_M, ...)`` for the
    geometry tensor) so the dn part can be concatenated to the matching queries with no
    shape gymnastics. Padded slots (where a sample has fewer than ``max_M`` GT elements)
    are filled with placeholder zeros and masked off via ``valid_mask``.
    """

    anchors_xy: torch.Tensor       # (B, P*max_M, 2) — noised centroids in normalized BEV
    target_geometry: torch.Tensor  # (B, P*max_M, K, 3) — ORIGINAL (un-noised) GT to reconstruct
    valid_mask: torch.Tensor       # (B, P*max_M) bool — True where the slot has real GT

    @property
    def num_dn(self) -> int:
        return int(self.anchors_xy.shape[1])


def build_dn_queries(
    gt_geometry_per_sample: list[torch.Tensor],
    *,
    num_groups: int,
    max_M: int,
    noise_scale_pos: float,
    bev_half_extent_m: float,
    device: torch.device,
    dtype: torch.dtype,
) -> DNBatch:
    """Construct a batched DN payload from per-sample GT.

    For each sample, takes the first ``max_M`` GT elements (excess dropped — caller picks
    ``max_M`` based on a typical GT count). Generates ``num_groups`` noised copies per GT.
    Each noised query carries:

    - An **anchor** = (GT centroid in VRF) + Gaussian noise scaled by ``noise_scale_pos``,
      then normalized to ``[-1, 1]`` BEV space via ``bev_half_extent_m``.
    - A **target geometry** = the ORIGINAL un-noised GT vertices in VRF metres (the
      reconstruction target).

    Padding: samples with fewer than ``max_M`` GT have padded slots (``valid_mask == False``)
    filled with zeros; the loss skips them.

    Returns a :class:`DNBatch`. Caller is responsible for applying the anchor → positional
    encoding (via the same ``pos_query_mlp`` the matching queries use) and for skipping the
    DN forward when ``num_dn == 0`` (e.g., empty-GT batch).
    """
    if max_M < 1:
        raise ValueError(f"max_M must be >= 1; got {max_M}")
    if num_groups < 1:
        raise ValueError(f"num_groups must be >= 1; got {num_groups}")

    B = len(gt_geometry_per_sample)
    K = gt_geometry_per_sample[0].shape[-2] if B > 0 and gt_geometry_per_sample[0].numel() > 0 else 0
    if K == 0:
        # Edge case: every sample has empty GT. Return an empty payload.
        for gt in gt_geometry_per_sample:
            if gt.numel() > 0:
                K = int(gt.shape[-2])
                break
    P_max_M = num_groups * max_M
    anchors_xy = torch.zeros(B, P_max_M, 2, device=device, dtype=dtype)
    target_geometry = torch.zeros(B, P_max_M, K, 3, device=device, dtype=dtype)
    valid_mask = torch.zeros(B, P_max_M, dtype=torch.bool, device=device)

    for b in range(B):
        gt = gt_geometry_per_sample[b].to(device=device, dtype=dtype)
        m_b = min(int(gt.shape[0]), max_M)
        if m_b == 0:
            continue
        gt = gt[:m_b]                                    # (m_b, K, 3)
        # GT centroid per element in VRF; normalize to [-1, 1] by dividing by half-extent.
        centroid_vrf = gt[..., :2].mean(dim=-2)          # (m_b, 2)
        centroid_norm = (centroid_vrf / bev_half_extent_m).clamp(-1.0, 1.0)
        # Repeat per group, then add Gaussian noise per slot.
        anchors_b = centroid_norm.unsqueeze(0).expand(num_groups, m_b, 2).reshape(-1, 2)
        anchors_b = anchors_b + torch.randn_like(anchors_b) * noise_scale_pos
        anchors_b = anchors_b.clamp(-1.0, 1.0)
        # Reconstruction target = original GT, repeated per group.
        target_b = gt.unsqueeze(0).expand(num_groups, m_b, K, 3).reshape(-1, K, 3)
        n_valid = anchors_b.shape[0]
        anchors_xy[b, :n_valid] = anchors_b
        target_geometry[b, :n_valid] = target_b
        valid_mask[b, :n_valid] = True

    return DNBatch(
        anchors_xy=anchors_xy,
        target_geometry=target_geometry,
        valid_mask=valid_mask,
    )


def build_dn_attn_mask(
    num_matching: int,
    num_dn: int,
    *,
    device: torch.device | None = None,
) -> torch.Tensor:
    """Build the ``(W, W)`` self-attention mask for ``[matching; dn]`` concatenated queries.

    Layout: indices ``[0, num_matching)`` are matching queries, ``[num_matching, W)`` are
    denoising. The mask blocks **matching → denoising** attention so denoising queries (which
    encode noised GT positions and would leak the answer) can't be read by matching queries.
    Denoising → matching is allowed (per DN-DETR sec 4.4: "whether the denoising part can
    see the matching part will not influence the performance").

    For ``P=1`` (single denoising group) no group-vs-group block is needed. Multi-group is
    a follow-up.

    ``True`` entries forbid attention; ``False`` allow.
    """
    W = num_matching + num_dn
    mask = torch.zeros(W, W, dtype=torch.bool, device=device)
    if num_dn > 0:
        mask[:num_matching, num_matching:] = True
    return mask


def dn_reconstruction_loss(
    dn_pred_presence_logits: torch.Tensor,   # (B, num_dn) — pre-sigmoid presence
    dn_pred_geometry: torch.Tensor,          # (B, num_dn, K, 3) — predicted vertices
    dn_target_geometry: torch.Tensor,        # (B, num_dn, K, 3) — original (un-noised) GT
    dn_valid_mask: torch.Tensor,             # (B, num_dn) bool
    *,
    geometry_kind: str = "polyline",
) -> dict[str, torch.Tensor]:
    """Per-batch DN reconstruction loss (no Hungarian — direct one-to-one).

    Each valid denoising slot's prediction is supervised to:
    - Recover the original (un-noised) GT vertices (geometry term, permutation-equivariant).
    - Predict ``presence = 1`` (every dn slot represents a real GT, by construction).

    Padded slots (``valid_mask == False``) contribute nothing to either term. Returned dict
    has keys ``dn_geometry``, ``dn_presence``, ``dn_total``. Caller weights ``dn_total``
    against the matching loss.
    """
    device = dn_pred_presence_logits.device
    dtype = dn_pred_presence_logits.dtype

    # Empty-DN edge case: caller passed zero-length tensors. Return zeros.
    if dn_pred_presence_logits.numel() == 0 or not dn_valid_mask.any():
        zero = torch.zeros((), device=device, dtype=dtype)
        return {"dn_geometry": zero, "dn_presence": zero, "dn_total": zero}

    valid = dn_valid_mask
    pres_pred = dn_pred_presence_logits[valid]                   # (n_valid,)
    pres_target = torch.ones_like(pres_pred)
    presence_term = F.binary_cross_entropy_with_logits(pres_pred, pres_target)

    geom_pred = dn_pred_geometry[valid]                          # (n_valid, K, 3)
    geom_target = dn_target_geometry[valid]                      # (n_valid, K, 3)
    geom_term = min_l1_perm_equivariant(geom_pred, geom_target, geometry_kind=geometry_kind).mean()

    return {
        "dn_geometry": geom_term,
        "dn_presence": presence_term,
        "dn_total": geom_term + presence_term,
    }


__all__ = [
    "DNBatch",
    "DNConfig",
    "build_dn_attn_mask",
    "build_dn_queries",
    "dn_reconstruction_loss",
]
