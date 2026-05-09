"""Pin the YAML → ``DNConfig`` marshalling step in ``training.setup._instantiate_head``.

The head YAML carries ``kwargs.dn`` as a plain dict (e.g. ``{enabled: true, max_M: 4, ...}``).
The head's ``__init__`` takes ``dn: DNConfig | None`` — not a dict. ``_instantiate_head``
must marshal the dict into a ``DNConfig`` dataclass before forwarding kwargs; otherwise
the head's first ``self.dn.enabled`` access raises ``AttributeError`` at training time.
"""
from __future__ import annotations

import heads  # noqa: F401  (registry side-effects)
import decoders  # noqa: F401  (registry side-effects)

from core.config import load_config
from training.dn_training import DNConfig
from training.setup import _instantiate_head, decoder_config_path, head_config_path


def test_instantiate_head_marshals_dn_dict_to_dn_config():
    """A head YAML with ``kwargs.dn = {enabled: true, max_M: 4, ...}`` ends up holding a
    ``DNConfig`` instance with the right values."""
    decoder_cfg = load_config(decoder_config_path("decoder:polyline"))
    DecoderCls = __import__("decoders.polyline", fromlist=["PolylineDecoder"]).PolylineDecoder
    decoder = DecoderCls(**decoder_cfg.get("kwargs", {}))

    # Synthesize the head config in-memory rather than mutating the on-disk YAML.
    head_cfg = load_config(head_config_path("head:curb"))
    head_cfg["kwargs"]["dn"] = {
        "enabled": True,
        "groups": 1,
        "max_M": 4,
        "noise_scale_pos": 0.3,
        "loss_weight": 0.5,
    }
    head = _instantiate_head("head:curb", head_cfg, in_channels=8, decoder=decoder)
    assert isinstance(head.dn, DNConfig)
    assert head.dn.enabled is True
    assert head.dn.max_M == 4
    assert head.dn.groups == 1
    assert head.dn.noise_scale_pos == 0.3
    assert head.dn.loss_weight == 0.5


def test_instantiate_head_with_dn_disabled_dict_still_marshals():
    """``dn: {enabled: false}`` in YAML still becomes a ``DNConfig(enabled=False)`` — the head
    must not store the raw dict."""
    decoder_cfg = load_config(decoder_config_path("decoder:polyline"))
    DecoderCls = __import__("decoders.polyline", fromlist=["PolylineDecoder"]).PolylineDecoder
    decoder = DecoderCls(**decoder_cfg.get("kwargs", {}))

    head_cfg = load_config(head_config_path("head:curb"))
    head_cfg["kwargs"]["dn"] = {"enabled": False}
    head = _instantiate_head("head:curb", head_cfg, in_channels=8, decoder=decoder)
    assert isinstance(head.dn, DNConfig)
    assert head.dn.enabled is False
