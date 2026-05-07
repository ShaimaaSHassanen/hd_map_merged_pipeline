"""``training.checkpoints`` — categorized save / load / save_best.

Covers the public contract of PR-4's checkpoint module:

- ``save_component`` writes ``<ckpt_dir>/<category>/<name>.pt`` plus a sibling ``.json``
  with ``category``, ``name``, ``saved_at`` (ISO-8601) and any extra metadata the caller
  passes. Round-trips through every documented category (backbones / heads / fusion /
  decoders).
- ``load_component`` returns ``False`` when the ``.pt`` is missing (cold-start signal,
  not an error) and ``True`` after a successful load.
- ``save_best`` only writes ``.best.pt`` on improvement under both ``mode="max"`` and
  ``mode="min"``. The previous best is preserved untouched when the new value loses.
"""
from __future__ import annotations

import json
from datetime import datetime

import pytest
import torch
from torch import nn

from training.checkpoints import load_component, save_best, save_component


def _tiny_module() -> nn.Module:
    return nn.Linear(2, 3)


@pytest.mark.parametrize("category", ["backbones", "heads", "fusion", "decoders"])
def test_save_component_round_trips_state_dict_for_every_category(tmp_path, category):
    """All four documented categories share the same on-disk shape.

    Writing under ``backbones / heads / fusion / decoders`` must always produce a
    ``<category>/<name>.pt`` + ``.json`` pair the loader reads back into a state-equivalent
    module.
    """
    src = _tiny_module()
    with torch.no_grad():
        for p in src.parameters():
            p.add_(torch.randn_like(p))
    saved_state = {k: v.clone() for k, v in src.state_dict().items()}

    pt_path = save_component(src, tmp_path, category=category, name="example", metadata={"step": 7})
    assert pt_path == tmp_path / category / "example.pt"
    assert pt_path.exists()
    assert pt_path.with_suffix(".json").exists()

    dst = _tiny_module()
    for p in dst.parameters():
        with torch.no_grad():
            p.zero_()
    ok = load_component(dst, tmp_path, category=category, name="example")
    assert ok is True
    for k, v in dst.state_dict().items():
        assert torch.equal(v, saved_state[k])


def test_load_component_missing_returns_false(tmp_path):
    """Cold start: missing ``.pt`` → ``False`` (no exception). The caller decides fallback."""
    dst = _tiny_module()
    ok = load_component(dst, tmp_path, category="heads", name="never_saved")
    assert ok is False


def test_save_component_metadata_shape_and_iso8601_timestamp(tmp_path):
    """``.json`` sibling carries category / name / saved_at + caller's extra fields.

    ``saved_at`` must be ISO-8601 parseable (``datetime.fromisoformat`` round-trips).
    """
    save_component(
        _tiny_module(),
        tmp_path,
        category="heads",
        name="curbs",
        metadata={"step": 42, "epoch": 3},
    )
    meta = json.loads((tmp_path / "heads" / "curbs.json").read_text())
    assert meta["category"] == "heads"
    assert meta["name"] == "curbs"
    assert meta["step"] == 42
    assert meta["epoch"] == 3
    parsed = datetime.fromisoformat(meta["saved_at"])
    assert parsed.tzinfo is not None  # UTC-aware


def test_save_best_writes_only_on_improvement_mode_max(tmp_path):
    """``mode='max'``: keep the larger value. Worse value leaves the previous best untouched."""
    m1 = _tiny_module()
    wrote = save_best(m1, tmp_path, category="heads", name="x", metric_value=0.5, metric_name="val_f1/macro", mode="max")
    assert wrote is True
    first_pt = (tmp_path / "heads" / "x.best.pt").read_bytes()

    # Lower value loses → no rewrite, file bytes must be unchanged.
    m2 = _tiny_module()
    with torch.no_grad():
        for p in m2.parameters():
            p.add_(torch.randn_like(p) + 1.0)
    wrote = save_best(m2, tmp_path, category="heads", name="x", metric_value=0.4, metric_name="val_f1/macro", mode="max")
    assert wrote is False
    assert (tmp_path / "heads" / "x.best.pt").read_bytes() == first_pt
    meta = json.loads((tmp_path / "heads" / "x.best.json").read_text())
    assert meta["metric_value"] == 0.5

    # Higher value wins → file overwritten with m2's state.
    wrote = save_best(m2, tmp_path, category="heads", name="x", metric_value=0.7, metric_name="val_f1/macro", mode="max")
    assert wrote is True
    meta = json.loads((tmp_path / "heads" / "x.best.json").read_text())
    assert meta["metric_value"] == 0.7
    assert meta["metric_mode"] == "max"


def test_save_best_writes_only_on_improvement_mode_min(tmp_path):
    """``mode='min'``: keep the smaller value (e.g. for loss-tracked best)."""
    m = _tiny_module()
    save_best(m, tmp_path, category="heads", name="x", metric_value=0.8, metric_name="val_loss/macro", mode="min")
    wrote_higher = save_best(m, tmp_path, category="heads", name="x", metric_value=0.9, metric_name="val_loss/macro", mode="min")
    assert wrote_higher is False
    wrote_lower = save_best(m, tmp_path, category="heads", name="x", metric_value=0.3, metric_name="val_loss/macro", mode="min")
    assert wrote_lower is True
    meta = json.loads((tmp_path / "heads" / "x.best.json").read_text())
    assert meta["metric_value"] == 0.3
    assert meta["metric_mode"] == "min"


def test_save_best_first_call_writes_unconditionally(tmp_path):
    """No prior ``.best.json`` → first call always writes (no comparison possible)."""
    wrote = save_best(
        _tiny_module(),
        tmp_path,
        category="fusion",
        name="dedup",
        metric_value=-1.0,
        metric_name="val_f1/macro",
        mode="max",
    )
    assert wrote is True
    assert (tmp_path / "fusion" / "dedup.best.pt").exists()


def test_save_best_invalid_mode_raises(tmp_path):
    """Mode must be one of the documented spellings."""
    with pytest.raises(ValueError, match="mode must be"):
        save_best(
            _tiny_module(),
            tmp_path,
            category="heads",
            name="x",
            metric_value=0.0,
            metric_name="val/foo",
            mode="middle",
        )
