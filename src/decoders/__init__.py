"""Top-level per-shape decoders — standalone trainable components.

A decoder maps fused query tokens ``(batch, num_queries, d_model)`` from any head to
geometry-shape-specific outputs (presence + control points / vertices). Decoders are
shape-agnostic about which element type they're decoding for: ``PolylineDecoder`` is
shared across all polyline-shaped heads (curbs, marking lines, lanes); ``PolygonDecoder``
serves marking polygons; future ``PointDecoder`` and ``LaneGraphEdgeDecoder`` arrive when
the corresponding heads do.

Heads stay focused on element-type semantics: queries, cross-attention, optional per-class
binary classifier, ``MapElement`` construction. Decoders stay focused on geometry decoding.
This separation lets fine-tuning a head's per-class classifier proceed without touching
the shared decoder's weights — the active-learning-loop invariant.

Decoders register under their own slot in the trainer's ``top_level_components["decoders"]``
dict and check-point under ``<ckpt_dir>/decoders/<name>.pt``. Heads receive a decoder
reference at construction time.

Each module imports below to fire the ``@register_decoder`` decorator side-effects.
"""

from decoders import polygon as _polygon  # noqa: F401  (registry side-effects)
from decoders import polyline as _polyline  # noqa: F401
