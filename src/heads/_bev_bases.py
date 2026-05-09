"""Reusable :class:`QueryHead` bases for ground-attending detection heads.

A head owns: queries, per-modality projection, cross-attention, optional per-class
classifier, and ``MapElement`` construction. A head **does not** own its decoder — the
geometry decoder is a separate top-level trainable component (:mod:`decoders`) shared
across heads of the same output shape (one ``PolylineDecoder`` instance serves curbs +
marking_line + road_topology; one ``PolygonDecoder`` instance serves marking_polygon).
The head receives a decoder reference at construction time and calls it during
``compute_loss`` / ``forward_inference``.

This split lets the active-learning fine-tuning flow update a single class's classifier
weights (``QueryHead.freeze_all_except_class``) without touching the shared decoder. The
decoder checkpoints under ``<ckpt_dir>/decoders/<name>.pt``; per-class classifier weights
checkpoint under ``<ckpt_dir>/heads/<head_name>/<class>.pt`` via the head's
``named_subcomponents``.

Concrete heads subclass :class:`BEVPolylineQueryHead` (single-class polyline),
:class:`BEVPolylineWithClassesQueryHead` (per-class polyline), or
:class:`BEVPolygonWithClassesQueryHead` (per-class polygon) and declare ``name``,
``element_type``, ``output_element_types``, plus optional ``default_classes`` for the
with-classes variants.
"""
from __future__ import annotations

from typing import Iterator, Type

import torch
from torch import nn

from branches.base import QueryHead
from branches.ground.targets import (
    ElementTargets,
    extract_polygon_targets,
    extract_polyline_targets,
)
from core.element import MapElement, SourceInfo
from core.element_types import ElementType
from core.geometry import Polygon3D, Polyline3D
from core.vrf import vrf_to_utm
from data.sample import Sample
from decoders._query_geometry import QueryGeometryDecoder
from fusion.decoder_layer import DecoderLayer
from fusion.hungarian import hungarian_match_batch
from fusion.positional import sin_pos_embedding_2d, sin_pos_embedding_anchor_xy
from heads._classifier import PerClassClassifier
from heads._constants import GROUND_MODALITY
from loaders.bev_image import BEV_HALF_EXTENT_M
from training.dn_training import DNConfig
from training.losses_set import set_prediction_loss


def _init_anchors(num_queries: int) -> torch.Tensor:
    """Initialize ``num_queries`` 2D anchors spread across normalized BEV space ``[-0.9, 0.9]``.

    Anchors are placed on a roughly-square grid (size ``ceil(sqrt(num_queries))²``) with the
    excess slots dropped from the end. Initialization on a grid (not random uniform) gives
    queries a deterministic spatial diversity from step 0 — the most direct fix for the
    DETR pathology where every query collapses to the same prediction.
    """
    side = int(num_queries ** 0.5) + (1 if num_queries ** 0.5 != int(num_queries ** 0.5) else 0)
    if side * side < num_queries:
        side += 1
    coords = torch.linspace(-0.9, 0.9, steps=max(side, 2))
    grid_y, grid_x = torch.meshgrid(coords, coords, indexing="ij")
    anchors = torch.stack([grid_x.flatten(), grid_y.flatten()], dim=-1)[:num_queries]
    return anchors.contiguous()


class _QueryHeadScaffold(QueryHead):
    """Common scaffold: queries + per-modality projection + cross-attention + optional classifier.

    The geometry decoder is **not** owned here — it is supplied via the ``decoder`` constructor
    argument and called inside ``compute_loss`` / ``forward_inference``. Subclasses set
    ``geometry_cls`` (``Polyline3D`` or ``Polygon3D``) and override :meth:`_build_targets`
    to return per-sample :class:`ElementTargets`.
    """

    attend_to: list[str] = [GROUND_MODALITY]
    geometry_cls: Type = Polyline3D
    presence_threshold: float = 0.5

    num_points: int
    classes: list[str]

    def __init__(
        self,
        *,
        decoder: QueryGeometryDecoder,
        num_queries: int,
        modality_in_channels: dict[str, int],
        classes: list[str] | None = None,
        num_attn_heads: int = 4,
        attn_dropout: float = 0.0,
        num_decoder_layers: int = 3,
        ffn_hidden: int | None = None,
        presence_threshold: float | None = None,
        dn: DNConfig | None = None,
    ) -> None:
        super().__init__()
        # ``d_model`` and ``num_points`` live on the decoder (single source of truth — the
        # decoder is shared across heads of the same output shape). The head reads them
        # from the decoder; head configs declare only what's genuinely per-head.
        self.d_model = decoder.d_model
        self.num_points = decoder.num_points
        self.num_queries = int(num_queries)
        self.num_decoder_layers = int(num_decoder_layers)
        self.classes = list(classes or [])
        if presence_threshold is not None:
            self.presence_threshold = float(presence_threshold)

        # DN-DETR denoising-training settings. ``dn.enabled=False`` (default) means
        # compute_loss takes the plain matching path with no extra cost. When True,
        # training-time forward passes append P × max_M noised-GT queries to the matching
        # queries; the attention mask blocks matching → denoising self-attention to prevent
        # GT leakage. At inference the dn part is always stripped (forward_inference uses
        # the matching-only `_attend`).
        self.dn = dn if dn is not None else DNConfig()

        # DAB-DETR formulation: queries split into a learnable 2D anchor in normalized BEV
        # space (used for sinusoidal positional encoding) + a learnable content embedding.
        # Anchors initialized from a uniform spread across [-0.9, 0.9] so each query starts
        # at a distinct spatial location, breaking the symmetry that causes vanilla DETR
        # queries to collapse to identical predictions.
        self.anchor_xy = nn.Parameter(_init_anchors(self.num_queries))
        self.content_query = nn.Parameter(torch.randn(self.num_queries, self.d_model) * 0.02)
        self.pos_query_mlp = nn.Sequential(
            nn.Linear(self.d_model, self.d_model),
            nn.ReLU(),
            nn.Linear(self.d_model, self.d_model),
        )

        # DN content embedding — broadcast across every denoising query slot. Single
        # embedding (not per-class) for the first cut; per-class label embeddings are an
        # extension (DN-DETR sec 4.5 — used by their Multi-class variant). Always created
        # so `dn_enabled` can be flipped on after a checkpoint loaded with it off; the
        # parameter just sits unused when `dn_enabled=False`.
        self.dn_content_embedding = nn.Parameter(torch.randn(self.d_model) * 0.02)

        self.modality_proj = nn.ModuleDict(
            {m: nn.Linear(int(c), self.d_model) for m, c in modality_in_channels.items()}
        )
        self.decoder_layers = nn.ModuleList(
            [
                DecoderLayer(
                    d_model=self.d_model,
                    num_heads=num_attn_heads,
                    ffn_hidden=ffn_hidden,
                    dropout=attn_dropout,
                )
                for _ in range(self.num_decoder_layers)
            ]
        )
        self.classifier: PerClassClassifier | None = (
            PerClassClassifier(d_model=self.d_model, class_names=self.classes)
            if self.classes
            else None
        )
        # Decoder is held as a non-submodule reference: assigning to a regular attribute
        # name (not via ``self.decoder = ...`` after super().__init__()) would register it
        # as a submodule, which would re-include the decoder's parameters under this head's
        # state_dict and double-checkpoint them. Use object.__setattr__ to bypass
        # ``nn.Module.__setattr__``'s submodule auto-registration.
        object.__setattr__(self, "_decoder", decoder)

    @property
    def decoder(self) -> QueryGeometryDecoder:
        """Read-only access to the externally-owned decoder."""
        return self._decoder

    def _build_kv_per_modality(
        self,
        features_per_branch: dict[str, torch.Tensor],
    ) -> tuple[dict[str, torch.Tensor], list[str], int]:
        """Build cross-attention key/value tensors per modality + return ``(kv, attend_to, B)``.

        Each available modality's ``(B, C_m, H_m, W_m)`` feature map is projected to
        ``d_model``, flattened to ``(B, H_m * W_m, d_model)``, augmented with 2D sinusoidal
        positional encoding. The ``attend_to`` list determines which modalities participate.
        Raises ``ValueError`` when no requested modality is present.
        """
        attend_to = self.attended_modalities(features_per_branch)
        if not attend_to:
            raise ValueError(
                f"head {type(self).__name__} declares attend_to={self.attend_to} but "
                f"none of those modalities are present in features_per_branch "
                f"(keys={sorted(features_per_branch)}). The dispatcher should have "
                f"skipped this head."
            )
        any_feat = features_per_branch[attend_to[0]]
        batch_size = int(any_feat.shape[0])
        kv_per_modality: dict[str, torch.Tensor] = {}
        for modality in attend_to:
            features = features_per_branch[modality]
            _, _, H, W = features.shape
            tokens = features.flatten(2).transpose(1, 2)
            tokens = self.modality_proj[modality](tokens)
            pos = sin_pos_embedding_2d(
                H, W, self.d_model, device=tokens.device, dtype=tokens.dtype
            )
            kv_per_modality[modality] = tokens + pos.unsqueeze(0)
        return kv_per_modality, attend_to, batch_size

    def _project_anchors_to_query(
        self,
        anchor_xy: torch.Tensor,
        content: torch.Tensor,
        batch_size: int,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """Build ``(queries, query_pos)`` from anchor coords + a content embedding.

        Single source of truth for the DAB anchor → positional-query pipeline; used by both
        the matching path (``self.anchor_xy`` + per-query ``self.content_query``) and the
        DN path (noised-GT centroids + a single broadcast ``self.dn_content_embedding``).

        Accepts:
        - ``anchor_xy``: ``(N, 2)`` learned anchors OR ``(B, N, 2)`` per-sample anchors.
        - ``content``: ``(N, D)`` per-query content OR ``(D,)`` single-vector content.

        Returns ``(queries, query_pos)`` both shape ``(B, N, D)``.
        """
        if anchor_xy.dim() == 2:
            anchor_pe = sin_pos_embedding_anchor_xy(anchor_xy, self.d_model)
            query_pos = self.pos_query_mlp(anchor_pe).unsqueeze(0).expand(batch_size, -1, -1).contiguous()
        else:
            B, N, _ = anchor_xy.shape
            anchor_pe = sin_pos_embedding_anchor_xy(anchor_xy.reshape(-1, 2), self.d_model).reshape(B, N, self.d_model)
            query_pos = self.pos_query_mlp(anchor_pe)

        if content.dim() == 1:
            queries = content.unsqueeze(0).unsqueeze(0).expand(batch_size, query_pos.shape[1], self.d_model).contiguous()
        elif content.dim() == 2:
            queries = content.unsqueeze(0).expand(batch_size, -1, -1).contiguous()
        else:
            queries = content.contiguous()
        return queries, query_pos

    def _build_matching_queries(self, batch_size: int) -> tuple[torch.Tensor, torch.Tensor]:
        """Return ``(queries, query_pos)`` for the matching part — DAB-style anchor + content.

        Both shape ``(B, num_queries, d_model)``. Thin wrapper around
        :meth:`_project_anchors_to_query` with the matching-path's anchor + content tensors.
        """
        return self._project_anchors_to_query(self.anchor_xy, self.content_query, batch_size)

    def _run_decoder_layers(
        self,
        queries: torch.Tensor,
        query_pos: torch.Tensor,
        kv_per_modality: dict[str, torch.Tensor],
        attend_to: list[str],
        *,
        attn_mask: torch.Tensor | None = None,
        key_padding_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Run the multi-layer decoder stack with optional attention / padding masks."""
        for layer in self.decoder_layers:
            queries = layer(
                queries, kv_per_modality, attend_to,
                query_pos=query_pos,
                attn_mask=attn_mask,
                key_padding_mask=key_padding_mask,
            )
        return queries

    def _attend(self, features_per_branch: dict[str, torch.Tensor]) -> torch.Tensor:
        """Run the matching-only forward pass — used by ``forward_inference`` and the
        non-DN ``compute_loss`` path.

        Returns ``(B, num_queries, d_model)`` — the per-query content embeddings after the
        full decoder stack. The DN training path uses :meth:`_build_kv_per_modality` +
        :meth:`_build_matching_queries` + :meth:`_run_decoder_layers` directly so it can
        concatenate denoising queries before the decoder.
        """
        kv_per_modality, attend_to, batch_size = self._build_kv_per_modality(features_per_branch)
        queries, query_pos = self._build_matching_queries(batch_size)
        return self._run_decoder_layers(queries, query_pos, kv_per_modality, attend_to)

    def _add_anchor_offset(
        self,
        decoder_geometry: torch.Tensor,
        anchor_xy_normalized: torch.Tensor,
    ) -> torch.Tensor:
        """Treat the geometry decoder's output as a per-vertex DELTA from the query's anchor
        and return the absolute VRF vertex tensor (DAB-DETR convention, sec 3.2 — "queries
        as anchor boxes; the network predicts offsets").

        Without this, the geometry MLP must learn to output absolute VRF coordinates from
        the query's content embedding alone — and at random init it outputs ≈ 0 for every
        query, collapsing every prediction to ego (VRF origin). With the offset, the
        anchor's grid initialization gives every query a different *starting* position;
        the decoder only needs to learn the small refinement.

        Inputs:
        - ``decoder_geometry``: ``(B, N, K, 3)`` — raw decoder output (delta).
        - ``anchor_xy_normalized``: ``(N, 2)`` (matching path) or ``(B, N, 2)`` (DN path) —
          per-query anchor in normalized BEV space ``[-1, 1]``.

        Returns ``(B, N, K, 3)`` — absolute VRF vertices.
        """
        anchor_metres = anchor_xy_normalized * BEV_HALF_EXTENT_M
        if anchor_metres.dim() == 2:
            anchor_metres = anchor_metres.unsqueeze(0)              # (1, N, 2) — broadcasts over batch
        anchor_xyz = anchor_metres.unsqueeze(-2)                    # (..., N, 1, 2) — broadcasts over K vertices
        out = decoder_geometry.clone()
        out[..., :2] = out[..., :2] + anchor_xyz
        return out

    def _build_targets(self, sample: Sample) -> ElementTargets:
        """Subclass hook returning ``ElementTargets`` for one sample."""
        raise NotImplementedError

    def forward_inference(
        self,
        features_per_branch: dict[str, torch.Tensor],
        sample: Sample,
    ) -> list[MapElement]:
        queries = self._attend(features_per_branch)
        out = self.decoder(queries)
        # Add the per-query anchor offset (DAB-DETR — decoder predicts delta-from-anchor).
        out["geometry"] = self._add_anchor_offset(out["geometry"], self.anchor_xy)
        presence = torch.sigmoid(out["presence"])[0]
        geometry = out["geometry"][0].detach().cpu().numpy()
        class_probs = (
            {c: torch.sigmoid(l[0]) for c, l in self.classifier(queries).items()}
            if self.classifier is not None
            else None
        )
        keep_idx = (presence > self.presence_threshold).nonzero(as_tuple=False).squeeze(-1)
        elements: list[MapElement] = []
        pose = sample.sample_pose
        source = SourceInfo(branch="", head=self.name, sample_id=sample.key)
        for i in keep_idx.tolist():
            if class_probs is not None:
                kind, kind_prob = _argmax_class(class_probs, i)
            else:
                kind, kind_prob = None, 1.0
            utm_xyz = vrf_to_utm(geometry[i], pose.x_utm, pose.y_utm, pose.yaw_deg)
            elements.append(
                MapElement(
                    element_type=self.element_type,
                    geometry=self.geometry_cls(points=utm_xyz),
                    attributes={"kind": kind} if kind is not None else {},
                    confidence=float(presence[i].item() * kind_prob),
                    source=source,
                )
            )
        return elements

    def compute_loss(
        self,
        features_per_branch: dict[str, torch.Tensor],
        samples: list[Sample],
    ) -> torch.Tensor:
        """Per-batch training loss — matching path + (when enabled) DN denoising path.

        When ``self.dn_enabled and self.training`` is True, the forward pass concatenates
        ``[matching; denoising]`` queries and supervises the denoising part with a
        reconstruction loss against the un-noised GT. The matching path is unchanged
        (Hungarian + perm-equivariant L1 + edge-direction + class). DN is purely additive
        auxiliary supervision. At inference time DN is stripped (``forward_inference`` calls
        plain ``_attend``).
        """
        self._require_gt_batch(samples)
        targets: list[ElementTargets] = [self._build_targets(s) for s in samples]
        gt_geometry_per_sample = [t.geometry for t in targets]
        geometry_kind = "polygon" if self.geometry_cls is Polygon3D else "polyline"

        if self.dn.enabled and self.training:
            return self._compute_loss_with_dn(
                features_per_branch, targets, gt_geometry_per_sample, geometry_kind,
            )
        # Matching-only path: plain forward through the decoder, then standard set loss.
        queries = self._attend(features_per_branch)
        return self._matching_loss_from_decoder_out(
            queries, targets, gt_geometry_per_sample, geometry_kind,
        )

    def _run_matching_dn_concat(
        self,
        matching_queries: torch.Tensor,
        matching_pos: torch.Tensor,
        dn_queries: torch.Tensor,
        dn_pos: torch.Tensor,
        dn_valid_mask: torch.Tensor,
        kv_per_modality: dict[str, torch.Tensor],
        attend_to: list[str],
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """Concat ``[matching; dn]``, run the decoder with the right masks, split the output.

        Returns ``(matching_out, dn_out)``. The attention mask blocks matching → denoising
        self-attention (preventing GT leakage); the key-padding mask suppresses padded
        denoising slots (samples with fewer than ``dn_max_M`` GT).
        """
        from training.dn_training import build_dn_attn_mask

        N = matching_queries.shape[1]
        device = matching_queries.device
        all_queries = torch.cat([matching_queries, dn_queries], dim=1)
        all_pos = torch.cat([matching_pos, dn_pos], dim=1)
        attn_mask = build_dn_attn_mask(N, dn_queries.shape[1], device=device)
        matching_valid = torch.ones(matching_queries.shape[:2], dtype=torch.bool, device=device)
        all_key_padding = ~torch.cat([matching_valid, dn_valid_mask], dim=1)
        all_out = self._run_decoder_layers(
            all_queries, all_pos, kv_per_modality, attend_to,
            attn_mask=attn_mask, key_padding_mask=all_key_padding,
        )
        return all_out[:, :N], all_out[:, N:]

    def _compute_loss_with_dn(
        self,
        features_per_branch: dict[str, torch.Tensor],
        targets: list[ElementTargets],
        gt_geometry_per_sample: list[torch.Tensor],
        geometry_kind: str,
    ) -> torch.Tensor:
        """Joint matching + denoising forward pass; sums the two losses with ``dn.loss_weight``.

        Single decoder forward over ``[matching; denoising]`` concat (via
        :meth:`_run_matching_dn_concat`). Falls through to matching-only when no sample in
        the batch has any GT (denoising payload would be empty).
        """
        from training.dn_training import build_dn_queries, dn_reconstruction_loss

        kv_per_modality, attend_to, batch_size = self._build_kv_per_modality(features_per_branch)
        matching_queries, matching_pos = self._build_matching_queries(batch_size)

        if not any(g.shape[0] > 0 for g in gt_geometry_per_sample):
            queries = self._run_decoder_layers(matching_queries, matching_pos, kv_per_modality, attend_to)
            return self._matching_loss_from_decoder_out(
                queries, targets, gt_geometry_per_sample, geometry_kind,
            )

        dn_batch = build_dn_queries(
            gt_geometry_per_sample,
            num_groups=self.dn.groups,
            max_M=self.dn.max_M,
            noise_scale_pos=self.dn.noise_scale_pos,
            bev_half_extent_m=BEV_HALF_EXTENT_M,
            device=matching_queries.device,
            dtype=matching_queries.dtype,
        )
        # DN queries: noised anchors → positional encoding via the shared MLP; content
        # is the single broadcast learnable embedding (DN-DETR sec 4.5 — single label
        # embedding for class-agnostic heads; per-class extension is a later option).
        dn_queries, dn_pos = self._project_anchors_to_query(
            dn_batch.anchors_xy, self.dn_content_embedding, batch_size,
        )

        matching_out, dn_out = self._run_matching_dn_concat(
            matching_queries, matching_pos,
            dn_queries, dn_pos, dn_batch.valid_mask,
            kv_per_modality, attend_to,
        )

        matching_loss = self._matching_loss_from_decoder_out(
            matching_out, targets, gt_geometry_per_sample, geometry_kind,
        )
        dn_decoded = self.decoder(dn_out)
        # DN reconstruction targets are in absolute VRF, so the dn predictions need the
        # same anchor → absolute conversion as the matching path. dn_batch.anchors_xy is
        # the noised GT centroid (per-sample, shape (B, num_dn, 2)).
        dn_decoded["geometry"] = self._add_anchor_offset(
            dn_decoded["geometry"], dn_batch.anchors_xy,
        )
        dn_terms = dn_reconstruction_loss(
            dn_pred_presence_logits=dn_decoded["presence"],
            dn_pred_geometry=dn_decoded["geometry"],
            dn_target_geometry=dn_batch.target_geometry,
            dn_valid_mask=dn_batch.valid_mask,
            geometry_kind=geometry_kind,
        )
        return matching_loss + self.dn.loss_weight * dn_terms["dn_total"]

    def _matching_loss_from_decoder_out(
        self,
        matching_out: torch.Tensor,
        targets: list[ElementTargets],
        gt_geometry_per_sample: list[torch.Tensor],
        geometry_kind: str,
    ) -> torch.Tensor:
        """Compute the matching-path loss given the decoder's output for the matching slice.

        Factored out so both ``_compute_loss_matching_only`` and ``_compute_loss_with_dn``
        share the same matching-path code (Hungarian + perm-equivariant L1 + edge-direction
        + per-class classification).
        """
        out = self.decoder(matching_out)
        out["geometry"] = self._add_anchor_offset(out["geometry"], self.anchor_xy)
        class_logits = self.classifier(matching_out) if self.classifier is not None else None
        matches = hungarian_match_batch(
            pred_geometry=out["geometry"],
            pred_presence_logits=out["presence"],
            gt_geometry_per_sample=gt_geometry_per_sample,
            geometry_kind=geometry_kind,
        )
        loss_terms = set_prediction_loss(
            pred_presence_logits=out["presence"],
            pred_geometry=out["geometry"],
            gt_geometry_per_sample=gt_geometry_per_sample,
            matches=matches,
            pred_class_logits=class_logits,
            gt_class_per_sample=[t.classes for t in targets] if self.classes else None,
            geometry_kind=geometry_kind,
        )
        return loss_terms["total"]

    def named_subcomponents(self) -> Iterator[tuple[str, nn.Module]]:
        """Per-class checkpoint layout — each class's binary classifier saves independently.

        Yielded only when the head has classes; single-class heads return an empty
        iterator and the bundled ``heads/<head_name>.pt`` checkpoint owns the entire
        weight set.
        """
        if self.classifier is None:
            return iter(())
        return self.classifier.named_class_modules()

    def freeze_all_except_class(self, class_name: str) -> None:
        if self.classifier is None:
            raise NotImplementedError(
                f"{type(self).__name__} has no per-class classifier; "
                "override freeze_all_except_class for non-classifier heads."
            )
        self.classifier.freeze_all_except(class_name)


class BEVPolylineQueryHead(_QueryHeadScaffold):
    """Single-class polyline detection head (curb / lane).

    Each query predicts (presence, polyline_control_points). Inference emits one
    :class:`MapElement` with ``element_type=self.element_type`` and a :class:`Polyline3D`
    geometry per query whose presence exceeds ``presence_threshold``.
    """

    element_type: ElementType
    geometry_cls: Type = Polyline3D

    def __init__(
        self,
        *,
        decoder: QueryGeometryDecoder,
        in_channels: int = 256,
        num_queries: int = 50,
        num_attn_heads: int = 4,
        attn_dropout: float = 0.0,
        num_decoder_layers: int = 3,
        ffn_hidden: int | None = None,
        presence_threshold: float | None = None,
        dn: DNConfig | None = None,
    ) -> None:
        super().__init__(
            decoder=decoder,
            num_queries=num_queries,
            modality_in_channels={GROUND_MODALITY: in_channels},
            classes=None,
            num_attn_heads=num_attn_heads,
            attn_dropout=attn_dropout,
            num_decoder_layers=num_decoder_layers,
            ffn_hidden=ffn_hidden,
            presence_threshold=presence_threshold,
            dn=dn,
        )
        self.in_channels = int(in_channels)

    def _build_targets(self, sample: Sample) -> ElementTargets:
        return extract_polyline_targets(
            sample,
            element_type=self.element_type,
            num_points=self.num_points,
        )


class BEVPolylineWithClassesQueryHead(_QueryHeadScaffold):
    """Per-class polyline detection head (marking line: detect-then-classify in one head).

    Each query predicts (presence, polyline_control_points) and additionally a per-class
    binary logit. Per-class classifiers are independent (no softmax coupling); adding a
    class registers a new sub-module; freezing all-except-one freezes every other class's
    head and the trunk + queries + cross-attention + decoder.

    Emits one :class:`MapElement` per surviving query with ``attributes["kind"]`` set to
    the class with the highest binary-logit (single-label assumption — schema supports
    multi-label but exporters expect a single ``kind``).
    """

    element_type: ElementType
    default_classes: list[str] = []
    geometry_cls: Type = Polyline3D

    def __init__(
        self,
        *,
        decoder: QueryGeometryDecoder,
        in_channels: int = 256,
        num_queries: int = 100,
        classes: list[str] | None = None,
        num_attn_heads: int = 4,
        attn_dropout: float = 0.0,
        num_decoder_layers: int = 3,
        ffn_hidden: int | None = None,
        presence_threshold: float | None = None,
        dn: DNConfig | None = None,
    ) -> None:
        super().__init__(
            decoder=decoder,
            num_queries=num_queries,
            modality_in_channels={GROUND_MODALITY: in_channels},
            classes=list(classes or self.default_classes),
            num_attn_heads=num_attn_heads,
            attn_dropout=attn_dropout,
            num_decoder_layers=num_decoder_layers,
            ffn_hidden=ffn_hidden,
            presence_threshold=presence_threshold,
            dn=dn,
        )
        self.in_channels = int(in_channels)

    def _build_targets(self, sample: Sample) -> ElementTargets:
        return extract_polyline_targets(
            sample,
            element_type=self.element_type,
            num_points=self.num_points,
            classes=self.classes,
        )


class BEVPolygonWithClassesQueryHead(_QueryHeadScaffold):
    """Per-class polygon detection head (marking polygon)."""

    element_type: ElementType
    default_classes: list[str] = []
    geometry_cls: Type = Polygon3D

    def __init__(
        self,
        *,
        decoder: QueryGeometryDecoder,
        in_channels: int = 256,
        num_queries: int = 80,
        classes: list[str] | None = None,
        num_attn_heads: int = 4,
        attn_dropout: float = 0.0,
        num_decoder_layers: int = 3,
        ffn_hidden: int | None = None,
        presence_threshold: float | None = None,
        dn: DNConfig | None = None,
    ) -> None:
        super().__init__(
            decoder=decoder,
            num_queries=num_queries,
            modality_in_channels={GROUND_MODALITY: in_channels},
            classes=list(classes or self.default_classes),
            num_attn_heads=num_attn_heads,
            attn_dropout=attn_dropout,
            num_decoder_layers=num_decoder_layers,
            ffn_hidden=ffn_hidden,
            presence_threshold=presence_threshold,
            dn=dn,
        )
        self.in_channels = int(in_channels)

    def _build_targets(self, sample: Sample) -> ElementTargets:
        return extract_polygon_targets(
            sample,
            num_points=self.num_points,
            classes=self.classes,
        )


def _argmax_class(
    class_probs: dict[str, torch.Tensor],
    query_idx: int,
) -> tuple[str | None, float]:
    """Return ``(class_name, prob)`` for the highest-probability class on a single query.

    Returns ``(None, 1.0)`` when no class fires above 0.5 — caller emits the element
    without a ``kind`` attribute. Multi-label use cases emit one element per class above
    threshold; the schema supports it but the current exporters expect a single ``kind``.
    """
    best_cls: str | None = None
    best_p = 0.5
    for c, probs in class_probs.items():
        p = float(probs[query_idx].item())
        if p > best_p:
            best_p = p
            best_cls = c
    return best_cls, best_p


__all__ = [
    "BEVPolygonWithClassesQueryHead",
    "BEVPolylineQueryHead",
    "BEVPolylineWithClassesQueryHead",
]
