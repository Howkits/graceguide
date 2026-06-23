from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.yaml"
LOCAL_CONFIG_PATH = PROJECT_ROOT / "config.local.yaml"

DEFAULT_CONFIG: dict[str, Any] = {
    "window": {"x": None, "y": None},
    "whisper": {"fade_seconds": 12},
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config() -> dict[str, Any]:
    config = deepcopy(DEFAULT_CONFIG)
    for path in (CONFIG_PATH, LOCAL_CONFIG_PATH):
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as handle:
            loaded = yaml.safe_load(handle) or {}
        config = _deep_merge(config, loaded)
    return config


def save_window_position(x: int, y: int) -> None:
    local: dict[str, Any] = {}
    if LOCAL_CONFIG_PATH.exists():
        with LOCAL_CONFIG_PATH.open(encoding="utf-8") as handle:
            local = yaml.safe_load(handle) or {}
    window = local.setdefault("window", {})
    window["x"] = x
    window["y"] = y
    with LOCAL_CONFIG_PATH.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(local, handle, allow_unicode=True, sort_keys=False)
