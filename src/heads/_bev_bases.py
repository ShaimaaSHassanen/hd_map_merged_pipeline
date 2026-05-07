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
from fusion.cross_attention import CrossAttentionBlock
from fusion.hungarian import hungarian_match_batch
from fusion.positional import sin_pos_embedding_2d
from heads._classifier import PerClassClassifier
from heads._constants import GROUND_MODALITY
from training.losses_set import set_prediction_loss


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
        presence_threshold: float | None = None,
    ) -> None:
        super().__init__()
        # ``d_model`` and ``num_points`` live on the decoder (single source of truth — the
        # decoder is shared across heads of the same output shape). The head reads them
        # from the decoder; head configs declare only what's genuinely per-head.
        self.d_model = decoder.d_model
        self.num_points = decoder.num_points
        self.num_queries = int(num_queries)
        self.classes = list(classes or [])
        if presence_threshold is not None:
            self.presence_threshold = float(presence_threshold)
        self.queries = nn.Parameter(torch.randn(self.num_queries, self.d_model) * 0.02)
        self.modality_proj = nn.ModuleDict(
            {m: nn.Linear(int(c), self.d_model) for m, c in modality_in_channels.items()}
        )
        self.attn = CrossAttentionBlock(
            d_model=self.d_model, num_heads=num_attn_heads, dropout=attn_dropout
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

    def _attend(self, features_per_branch: dict[str, torch.Tensor]) -> torch.Tensor:
        """Run cross-attention over the available subset of ``self.attend_to``.

        Each available modality's ``(B, C_m, H_m, W_m)`` feature map is projected to
        ``d_model``, flattened to ``(B, H_m * W_m, d_model)``, augmented with a 2D
        sinusoidal positional embedding, then concatenated along the sequence dimension by
        :class:`CrossAttentionBlock`. Returns ``(B, num_queries, d_model)``.

        Raises ``ValueError`` if **none** of ``self.attend_to`` are available — the head
        has nothing to attend to. The trainer / runner pre-checks this and skips the head
        outright; this raise is the safety net.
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
        batch_size = any_feat.shape[0]
        kv_per_modality: dict[str, torch.Tensor] = {}
        for modality in attend_to:
            features = features_per_branch[modality]
            B, C, H, W = features.shape
            tokens = features.flatten(2).transpose(1, 2)
            tokens = self.modality_proj[modality](tokens)
            pos = sin_pos_embedding_2d(
                H, W, self.d_model, device=tokens.device, dtype=tokens.dtype
            )
            kv_per_modality[modality] = tokens + pos.unsqueeze(0)
        queries = self.queries.unsqueeze(0).expand(batch_size, -1, -1).contiguous()
        return self.attn(queries, kv_per_modality, attend_to)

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
        self._require_gt_batch(samples)
        queries = self._attend(features_per_branch)
        out = self.decoder(queries)
        class_logits = self.classifier(queries) if self.classifier is not None else None
        targets: list[ElementTargets] = [self._build_targets(s) for s in samples]
        gt_geometry_per_sample = [t.geometry for t in targets]
        matches = hungarian_match_batch(
            pred_geometry=out["geometry"],
            pred_presence_logits=out["presence"],
            gt_geometry_per_sample=gt_geometry_per_sample,
        )
        loss_terms = set_prediction_loss(
            pred_presence_logits=out["presence"],
            pred_geometry=out["geometry"],
            gt_geometry_per_sample=gt_geometry_per_sample,
            matches=matches,
            pred_class_logits=class_logits,
            gt_class_per_sample=[t.classes for t in targets] if self.classes else None,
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
        presence_threshold: float | None = None,
    ) -> None:
        super().__init__(
            decoder=decoder,
            num_queries=num_queries,
            modality_in_channels={GROUND_MODALITY: in_channels},
            classes=None,
            num_attn_heads=num_attn_heads,
            attn_dropout=attn_dropout,
            presence_threshold=presence_threshold,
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
        presence_threshold: float | None = None,
    ) -> None:
        super().__init__(
            decoder=decoder,
            num_queries=num_queries,
            modality_in_channels={GROUND_MODALITY: in_channels},
            classes=list(classes or self.default_classes),
            num_attn_heads=num_attn_heads,
            attn_dropout=attn_dropout,
            presence_threshold=presence_threshold,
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
        presence_threshold: float | None = None,
    ) -> None:
        super().__init__(
            decoder=decoder,
            num_queries=num_queries,
            modality_in_channels={GROUND_MODALITY: in_channels},
            classes=list(classes or self.default_classes),
            num_attn_heads=num_attn_heads,
            attn_dropout=attn_dropout,
            presence_threshold=presence_threshold,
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
