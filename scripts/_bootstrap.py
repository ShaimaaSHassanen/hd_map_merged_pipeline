"""Bootstrap shared by every CLI script in this directory.

- Adds ``src/`` to ``sys.path`` so imports resolve without ``pip install -e .``.
- Loads variables from a project-root ``.env`` if one exists, so configs that reference
  ``${oc.env:HD_MAP_DATASET_ROOT}`` etc. work without the user re-exporting them every shell.

In Docker we set ``PYTHONPATH=/app/src`` and inject env vars at runtime — both branches above
are no-ops there.
"""
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

# Reduce CUDA allocator fragmentation — load-bearing on small (≤ 8 GB) GPUs where the
# default allocator's fixed-block strategy can OOM despite having enough free memory.
# Cheap to set for every script; has no effect on CPU-only runs.
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")


def _load_dotenv() -> None:
    """Populate ``os.environ`` from ``<repo_root>/.env`` (skip variables already set).

    Uses ``python-dotenv`` when available; otherwise falls back to a tiny KEY=VALUE parser so
    the scripts still work in stripped-down environments.
    """
    env_file = _REPO_ROOT / ".env"
    if not env_file.exists():
        return
    try:
        from dotenv import load_dotenv  # type: ignore[import-not-found]

        load_dotenv(env_file, override=False)
        return
    except ImportError:
        pass
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv()
