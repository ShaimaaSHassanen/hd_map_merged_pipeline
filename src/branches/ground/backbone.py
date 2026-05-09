"""SegFormer backbone for the ground branch.

Wraps HuggingFace ``transformers.SegformerModel`` (ImageNet-pretrained MiT-B0..B5) and
adds a lightweight all-MLP decoder head per THMA. Input: BEV ``(B, 3, H, W)`` float in
``[0, 1]``. Output by default: per-pixel feature map at **stride-4** —
``(B, decoder_channels, H/4, W/4)`` — which is the natural fused resolution of the all-MLP
decoder. Query-based heads cross-attend over the flattened spatial extent of these features,
so seq_len = ``(H/4) * (W/4)``; emitting at input resolution would multiply seq_len by 16
and the attention-matrix memory by 256 with no information gain (a bilinear upsample adds no
spatial detail). A consumer that *does* need input-resolution output (e.g. a future
dense-mask head) can pass ``output_size=bev.shape[-2:]`` explicitly.

The all-MLP decoder follows Xie et al. 2021 (SegFormer paper):
- Project each of the 4 encoder feature maps (strides 4/8/16/32) to a common channel count.
- Upsample all to the largest resolution (stride 4).
- Concatenate and run a 1×1 conv at stride-4. (Optional final upsample to ``output_size``.)

Pretrained ImageNet weights are loaded by default to give the encoder a strong initialization.
The default variant ``MiT-B2`` matches THMA's choice; switch to ``B0`` for fast prototyping.
"""
from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F


# HuggingFace model IDs for the MiT encoder variants.
_VARIANT_TO_HF_ID = {
    "MiT-B0": "nvidia/mit-b0",
    "MiT-B1": "nvidia/mit-b1",
    "MiT-B2": "nvidia/mit-b2",
    "MiT-B3": "nvidia/mit-b3",
    "MiT-B4": "nvidia/mit-b4",
    "MiT-B5": "nvidia/mit-b5",
}


class _AllMLPDecoder(nn.Module):
    """SegFormer's lightweight decoder: 1×1 projections + concat + upsample."""

    def __init__(self, in_channels_per_stage: list[int], decoder_channels: int = 256) -> None:
        super().__init__()
        self.linear_c = nn.ModuleList(
            [nn.Conv2d(c, decoder_channels, kernel_size=1) for c in in_channels_per_stage]
        )
        self.linear_fuse = nn.Conv2d(
            decoder_channels * len(in_channels_per_stage), decoder_channels, kernel_size=1
        )
        self.dropout = nn.Dropout2d(p=0.1)
        self.decoder_channels = decoder_channels

    def forward(
        self,
        features: tuple[torch.Tensor, ...],
        output_size: tuple[int, int] | None = None,
    ) -> torch.Tensor:
        target_h, target_w = features[0].shape[-2:]  # stride 4 — natural fused resolution
        projected = []
        for fmap, proj in zip(features, self.linear_c):
            x = proj(fmap)
            if x.shape[-2:] != (target_h, target_w):
                x = F.interpolate(x, size=(target_h, target_w), mode="bilinear", align_corners=False)
            projected.append(x)
        fused = self.linear_fuse(torch.cat(projected, dim=1))
        fused = self.dropout(fused)
        # Only upsample to a different output size when explicitly requested. Query-based
        # heads (the only consumers today) cross-attend over the flattened spatial extent —
        # every additional pixel multiplies the attention-matrix size by ~16×, with no
        # information gain (the upsample is bilinear interpolation of the same stride-4
        # tokens). Default to the natural stride-4 resolution; a future dense-mask consumer
        # can opt into upsampling by passing output_size.
        if output_size is not None and fused.shape[-2:] != output_size:
            fused = F.interpolate(fused, size=output_size, mode="bilinear", align_corners=False)
        return fused


class SegFormerBackbone(nn.Module):
    """SegFormer encoder + all-MLP decoder.

    Returns a ``(B, decoder_channels, H/4, W/4)`` per-pixel feature map at **stride-4**, the
    natural fused resolution of the all-MLP decoder. Query-based heads (today's only
    consumers) cross-attend over this flattened spatial extent — emitting at input resolution
    would multiply the attention-matrix size by 256 with no information gain. A future
    dense-mask consumer that needs input-res output can subclass and override.
    """

    def __init__(
        self,
        variant: str = "MiT-B2",
        decoder_channels: int = 256,
        pretrained: bool = True,
    ) -> None:
        super().__init__()
        self.variant = variant
        self.decoder_channels = decoder_channels

        # Lazy import so the package can load without `transformers` installed (tests, schema-only ops).
        from transformers import SegformerConfig, SegformerModel

        if variant not in _VARIANT_TO_HF_ID:
            raise ValueError(f"Unknown SegFormer variant: {variant}. Pick one of {sorted(_VARIANT_TO_HF_ID)}.")

        if pretrained:
            self.encoder = SegformerModel.from_pretrained(_VARIANT_TO_HF_ID[variant])
        else:
            self.encoder = SegformerModel(SegformerConfig())

        # Always-on gradient checkpointing on the encoder. Self-attention at 1024×1024 input
        # resolution is the dominant activation cost; checkpointing trades a ~25 % compute
        # increase for ~30–40 % less activation memory. The forward + backward math is
        # identical, so this has zero impact on baseline numbers.
        #
        # SegformerModel doesn't set ``supports_gradient_checkpointing = True`` at the wrapper
        # level in transformers ≤ 4.x, but the inner SegformerEncoder consults a
        # ``gradient_checkpointing`` flag inside its forward loop. Try the wrapper API first
        # (newer versions); fall back to setting the flag on the inner encoder directly.
        try:
            self.encoder.gradient_checkpointing_enable()
        except (ValueError, AttributeError):
            inner = getattr(self.encoder, "encoder", None)
            if inner is not None and hasattr(inner, "gradient_checkpointing"):
                inner.gradient_checkpointing = True

        # Channel counts per encoder stage from the encoder config.
        stage_channels = list(self.encoder.config.hidden_sizes)
        self.decoder = _AllMLPDecoder(stage_channels, decoder_channels=decoder_channels)

    @property
    def out_channels(self) -> int:
        return self.decoder_channels

    def forward(self, bev: torch.Tensor) -> torch.Tensor:
        if bev.dim() != 4 or bev.shape[1] != 3:
            raise ValueError(f"SegFormerBackbone expects (B, 3, H, W); got {tuple(bev.shape)}")
        out = self.encoder(pixel_values=bev, output_hidden_states=True, return_dict=True)
        # ``hidden_states`` is a tuple of feature maps from each encoder stage (strides 4/8/16/32).
        features = out.hidden_states
        # Default output_size=None → decoder returns at stride-4 (the natural fused resolution).
        return self.decoder(features)


__all__ = ["SegFormerBackbone"]
