"""Per-run directory management — phase-grouped, with TB logs + checkpoints co-located.

On-disk layout::

    <runs_dir>/                              # ${HD_MAP_RUNS_DIR:-./runs}
      <phase>/                               # e.g. "phase_a", "phase_b_dn", "current"
        <run_name>/                          # default: ISO-8601 timestamp ("20260509T184500")
          manifest.json                      # snapshot of all configs + CLI args + git SHA
          tb/                                # TensorBoard event files for this run
            events.out.tfevents.…
          checkpoints/                       # per-component .pt + .json siblings
            backbones/<branch>.pt
            heads/<head>.pt
            decoders/<kind>.pt
            …

A new run goes into a fresh ``<run_name>`` subfolder so TB scalar series and checkpoints
never overwrite a prior run's. Auto-resume copies in the most recent prior run's
checkpoints as cold-start weights — see :func:`find_latest_run_with_checkpoints`.

Used by both training (``BranchTrainer``) and inference (``run_inference.py`` →
``build_runner_from_config``) so a single layout serves the entire workflow.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

CHECKPOINTS_SUBDIR = "checkpoints"
TB_SUBDIR = "tb"


def default_run_name(*, when: datetime | None = None) -> str:
    """Return the default ``<run_name>`` (ISO-8601 timestamp) — used when CLI doesn't override."""
    when = when or datetime.now(timezone.utc)
    return when.strftime("%Y%m%dT%H%M%S")


def resolve_run_dir(
    runs_root: Path,
    phase: str,
    run_name: str | None = None,
    *,
    create: bool = True,
) -> Path:
    """Return the directory for one training/inference run, creating it if requested.

    ``runs_root / phase / run_name`` — caller can then derive the ``tb/`` and
    ``checkpoints/`` subfolders via :data:`TB_SUBDIR` and :data:`CHECKPOINTS_SUBDIR`. When
    ``run_name`` is ``None`` it defaults to a UTC timestamp via :func:`default_run_name`.
    Set ``create=False`` to look up a path without side effects (e.g. for inference picking
    a specific historical run).
    """
    if not phase:
        raise ValueError("phase must be a non-empty string")
    run_name = run_name or default_run_name()
    run_dir = Path(runs_root) / phase / run_name
    if create:
        (run_dir / TB_SUBDIR).mkdir(parents=True, exist_ok=True)
        (run_dir / CHECKPOINTS_SUBDIR).mkdir(parents=True, exist_ok=True)
    return run_dir


def find_latest_run_with_checkpoints(
    runs_root: Path,
    phase: str,
    *,
    exclude: Path | None = None,
) -> Path | None:
    """Return the most recently-modified prior run dir in ``phase`` that has any ``.pt`` files.

    Used for auto-resume: a fresh training launch picks up the latest checkpointed run in
    the same phase and loads its weights as cold-start. ``exclude`` skips the current
    run's own dir (so a freshly-created empty run dir isn't picked up by its own resume).

    Returns ``None`` when no prior runs exist with checkpoints (true cold start).
    """
    phase_dir = Path(runs_root) / phase
    if not phase_dir.is_dir():
        return None
    candidates = []
    for run in phase_dir.iterdir():
        if not run.is_dir():
            continue
        if exclude is not None and run.resolve() == exclude.resolve():
            continue
        ckpt_dir = run / CHECKPOINTS_SUBDIR
        if ckpt_dir.is_dir() and any(ckpt_dir.rglob("*.pt")):
            candidates.append(run)
    if not candidates:
        return None
    return max(candidates, key=lambda r: r.stat().st_mtime)


def find_run(runs_root: Path, phase: str, run_name: str) -> Path:
    """Return the path to a specific named run in ``phase``. Raises :class:`FileNotFoundError`.

    Used for explicit ``--resume-from <name>`` and ``--from-run <phase>/<name>`` CLI flags.
    """
    run_dir = Path(runs_root) / phase / run_name
    if not run_dir.is_dir():
        raise FileNotFoundError(
            f"no run found at {run_dir} — check the runs_dir / phase / run_name spelling"
        )
    return run_dir


def resolve_resume_checkpoint_dir(
    runs_root: Path,
    phase: str,
    resume_from: str,
    *,
    exclude: Path | None = None,
) -> Path | None:
    """Convenience: :func:`resolve_resume_run` + append ``CHECKPOINTS_SUBDIR``.

    Returns the path to the resume run's ``checkpoints/`` subfolder (or ``None`` when there
    is no run to resume from). Use this from callers that only need the checkpoint dir
    (e.g. ``pipeline.runner.build_runner_from_config``); use :func:`resolve_resume_run`
    when you also need the run dir itself for logging or path comparison.
    """
    run = resolve_resume_run(runs_root, phase, resume_from, exclude=exclude)
    return None if run is None else run / CHECKPOINTS_SUBDIR


def resolve_resume_run(
    runs_root: Path,
    phase: str,
    resume_from: str,
    *,
    exclude: Path | None = None,
) -> Path | None:
    """Resolve the ``resume_from`` config field to a concrete prior run dir (or ``None``).

    ``resume_from`` can be:
    - ``"latest"`` — auto-resume from the most recent prior run with checkpoints (default).
    - ``"none"`` (or ``""``) — disable resume, cold-start every component.
    - any other string — interpret as an explicit ``<run_name>`` under ``<runs_root>/<phase>/``.

    ``exclude`` skips the current run's dir (so auto-resume doesn't try to resume from
    itself the moment its empty checkpoints subfolder is created).
    """
    val = (resume_from or "").strip().lower()
    if val in ("none", "off", "false", ""):
        return None
    if val == "latest":
        return find_latest_run_with_checkpoints(runs_root, phase, exclude=exclude)
    return find_run(runs_root, phase, resume_from)


def gather_git_info() -> dict[str, str | bool | None]:
    """Best-effort git SHA + dirty-tree flag, captured at run-launch time.

    Returns ``{"sha": "<7-char>", "dirty": bool}`` when git is reachable; ``{"sha": None,
    "dirty": None}`` when the call fails (e.g. running outside a checkout, no git
    binary). Used by :func:`write_run_manifest` so a saved manifest carries the exact
    code state behind the trained checkpoints.
    """
    import subprocess
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "--short=7", "HEAD"], text=True, stderr=subprocess.DEVNULL,
        ).strip()
        dirty = bool(subprocess.check_output(
            ["git", "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL,
        ).strip())
        return {"sha": sha, "dirty": dirty}
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return {"sha": None, "dirty": None}


def write_run_manifest(
    run_dir: Path,
    *,
    configs: dict,
    cli_args: list[str] | None = None,
    extra: dict | None = None,
) -> Path:
    """Write a per-run manifest capturing the exact configuration the run was launched with.

    Saves to ``run_dir / "manifest.json"`` (overwriting any prior manifest in the same run
    dir — there's only one launch per run dir by construction). Snapshot includes:

    - ``configs`` (caller-supplied) — every parsed config block (training / branch /
      heads / decoders / dataset / etc.). Whatever shape the caller passes is preserved.
    - ``cli_args`` (defaults to ``sys.argv[1:]``) — the actual command-line arguments.
    - ``git`` — git SHA + dirty-tree flag from :func:`gather_git_info`.
    - ``versions`` — Python and torch version strings, for cross-environment debugging.
    - ``started_at`` — UTC ISO-8601 timestamp.
    - ``extra`` (optional) — any extra dict the caller wants merged in (e.g. resolved
      run paths, the resume-from run name, dataset sample counts).

    Returns the manifest path. Used at training launch (``build_trainer``) and inference
    launch (``build_runner_from_config``) — same JSON format, written to different roots.
    """
    import json
    import sys
    import torch

    payload: dict = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "cli_args": list(cli_args) if cli_args is not None else list(sys.argv[1:]),
        "git": gather_git_info(),
        "versions": {"python": sys.version.split()[0], "torch": torch.__version__},
        "configs": configs,
    }
    if extra:
        payload["extra"] = extra

    out = run_dir / "manifest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, default=str))
    return out


__all__ = [
    "CHECKPOINTS_SUBDIR",
    "TB_SUBDIR",
    "default_run_name",
    "find_latest_run_with_checkpoints",
    "find_run",
    "gather_git_info",
    "resolve_resume_checkpoint_dir",
    "resolve_resume_run",
    "resolve_run_dir",
    "write_run_manifest",
]
