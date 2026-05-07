"""Round-trip every YAML in `configs/` through `core.config.load_config`.

The composition mechanism (``includes:`` + ``${oc.env:...}`` interpolation) is silent on
parse failures from outside the project root, so a quick "do all real configs load?" smoke
test catches drift early. This is the canonical config-keeper smoke check.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from core.config import load_config


_REPO_ROOT = Path(__file__).resolve().parents[2]
_CONFIGS = _REPO_ROOT / "configs"


def _all_yaml_files() -> list[Path]:
    return sorted(_CONFIGS.rglob("*.yaml"))


@pytest.fixture(autouse=True)
def _stub_env_interpolations(monkeypatch):
    """Provide harmless values for every ``${oc.env:VAR}`` interpolation the configs use.

    The configs reference ``HD_MAP_DATASET_ROOT``, ``HD_MAP_PRODUCTION_ROOT``,
    ``HD_MAP_CHECKPOINT_DIR``, ``HD_MAP_LOG_DIR``, ``HD_MAP_DEVICE``,
    ``HD_MAP_MIXED_PRECISION``. ``OmegaConf`` raises if any are unset and have no default.
    """
    for var in (
        "HD_MAP_DATASET_ROOT",
        "HD_MAP_PRODUCTION_ROOT",
        "HD_MAP_CHECKPOINT_DIR",
        "HD_MAP_LOG_DIR",
        "HD_MAP_DEVICE",
        "HD_MAP_MIXED_PRECISION",
    ):
        if not os.environ.get(var):
            monkeypatch.setenv(var, "/tmp/hdmp-stub")


@pytest.mark.parametrize("yaml_path", _all_yaml_files(), ids=lambda p: str(p.relative_to(_CONFIGS)))
def test_config_loads(yaml_path: Path) -> None:
    """Every YAML under `configs/` parses through the canonical loader."""
    cfg = load_config(yaml_path)
    assert isinstance(cfg, dict), f"{yaml_path} did not produce a dict"


def test_pipeline_yaml_resolves_includes() -> None:
    """`configs/pipeline.yaml` carries `includes:` — verify the dataset block is composed in."""
    cfg = load_config(_CONFIGS / "pipeline.yaml")
    assert "dataset" in cfg, "pipeline.yaml's `includes: [datasets/3dhd.yaml]` did not merge"
    assert cfg["dataset"]["name"] == "three_dhd"
    assert cfg["dataset"]["split"] == "test"
