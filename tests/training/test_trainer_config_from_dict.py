"""``TrainerConfig.from_dict`` — happy path + CLI overrides + loss-weight merging.

The factory builds a ``TrainerConfig`` from the ``training`` block of a parsed YAML, with
``--max-iters`` / ``--dry-run`` CLI overrides winning over the YAML value and per-head
``loss_weights`` injected from the caller (the train script assembles those from the
per-head configs; the trainer doesn't have the head registry information itself).
"""
from __future__ import annotations

from pathlib import Path

from training.trainer_base import TrainerConfig


def test_from_dict_happy_path_passes_through_known_keys():
    """Every documented training-block key lands on the corresponding ``TrainerConfig`` field."""
    raw = {
        "epochs": 7,
        "max_iters": 500,
        "batch_size": 4,
        "num_workers": 2,
        "learning_rate": 1e-3,
        "weight_decay": 1e-2,
        "grad_clip": 1.0,
        "runs_dir": "runs/exp0",
        "phase": "phase_a",
        "run_name": "20260509T180000",
        "resume_from": "none",
        "save_every_n_steps": 50,
        "track_best_metric": "val_loss/macro",
        "best_metric_mode": "min",
        "log_every_n_steps": 10,
        "val_every_n_epochs": 2,
        "val_every_n_steps_subset": 100,
        "val_every_n_steps_full": 250,
        "val_subset_size": 16,
        "device": "cpu",
        "mixed_precision": True,
    }
    cfg = TrainerConfig.from_dict(raw)
    assert cfg.epochs == 7
    assert cfg.max_iters == 500
    assert cfg.batch_size == 4
    assert cfg.num_workers == 2
    assert cfg.learning_rate == 1e-3
    assert cfg.weight_decay == 1e-2
    assert cfg.grad_clip == 1.0
    assert cfg.runs_dir == Path("runs/exp0")
    assert cfg.phase == "phase_a"
    assert cfg.run_name == "20260509T180000"
    assert cfg.resume_from == "none"
    assert cfg.save_every_n_steps == 50
    assert cfg.track_best_metric == "val_loss/macro"
    assert cfg.best_metric_mode == "min"
    assert cfg.log_every_n_steps == 10
    assert cfg.val_every_n_epochs == 2
    assert cfg.val_every_n_steps_subset == 100
    assert cfg.val_every_n_steps_full == 250
    assert cfg.val_subset_size == 16
    assert cfg.device == "cpu"
    assert cfg.mixed_precision is True


def test_from_dict_defaults_when_block_is_empty():
    """All keys default sensibly when the YAML block is ``{}``."""
    cfg = TrainerConfig.from_dict({})
    assert cfg.epochs == 10_000  # high sentinel — iter-based termination is primary
    assert cfg.max_iters is None
    assert cfg.runs_dir == Path("runs")
    assert cfg.phase == "current"
    assert cfg.run_name is None
    assert cfg.resume_from == "latest"
    assert cfg.loss_weights == {}
    assert cfg.dry_run is False
    # Both step-based val cadences default to disabled (None) so trainers without an
    # explicit YAML value don't fire mid-epoch validation.
    assert cfg.val_every_n_steps_subset is None
    assert cfg.val_every_n_steps_full is None


def test_from_dict_max_iters_override_wins_over_yaml():
    """``--max-iters`` CLI flag wins over a YAML ``max_iters``."""
    cfg = TrainerConfig.from_dict({"max_iters": 1000}, max_iters_override=42)
    assert cfg.max_iters == 42


def test_from_dict_dry_run_override_wins_over_yaml():
    """``--dry-run`` CLI flag wins over a YAML ``dry_run``."""
    yaml_says_no = TrainerConfig.from_dict({"dry_run": False}, dry_run_override=True)
    assert yaml_says_no.dry_run is True
    yaml_says_yes = TrainerConfig.from_dict({"dry_run": True}, dry_run_override=False)
    # ``dry_run_override=False`` is the parser default (``store_true``); YAML still wins.
    assert yaml_says_yes.dry_run is True


def test_from_dict_loss_weights_passthrough():
    """Caller-supplied ``loss_weights`` lands on ``cfg.loss_weights`` verbatim."""
    weights = {"curbs": 1.0, "marking_line_detector": 2.0, "marking_line_classifier": 3.0}
    cfg = TrainerConfig.from_dict({}, loss_weights=weights)
    assert cfg.loss_weights == weights


def test_from_dict_mixed_precision_string_coerces_via_as_bool():
    """``mixed_precision`` from a ``${oc.env:...}`` interpolation arrives as a string.

    The factory must route that through ``core.config.as_bool`` — ``"false"`` → ``False``,
    not ``True`` (which is what ``bool("false")`` would return).
    """
    cfg = TrainerConfig.from_dict({"mixed_precision": "false"})
    assert cfg.mixed_precision is False
    cfg = TrainerConfig.from_dict({"mixed_precision": "true"})
    assert cfg.mixed_precision is True
