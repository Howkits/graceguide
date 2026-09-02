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
    "logging": {"enabled": True, "directory": "logs"},
    "hotkey": {"enabled": True, "modifiers": ["alt"], "key": "g"},
    "screenshot": {"enabled": True, "max_width": 1280},
    "preferences": {
        "last_topic_id": None,
        "include_screenshot": True,
        "in_combat": False,
        "tts_enabled": True,
        "soft_nudge_enabled": True,
    },
    "tts": {
        "enabled": True,
        "voice": "zh-CN-YunxiNeural",
        "rate": "+8%",
    },
    "soft_nudge": {
        "enabled": True,
        "idle_seconds": 240,
        "death_whisper_threshold": 3,
        "cooldown_seconds": 120,
    },
    "llm": {
        "provider": "deepseek",
        "api_key": "",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-v4-flash",
        "max_tokens": 120,
        "temperature": 0.4,
        "vision_enabled": True,
    },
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


def _load_local_config() -> dict[str, Any]:
    if not LOCAL_CONFIG_PATH.exists():
        return {}
    with LOCAL_CONFIG_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def _save_local_config(local: dict[str, Any]) -> None:
    with LOCAL_CONFIG_PATH.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(local, handle, allow_unicode=True, sort_keys=False)


def save_window_position(x: int, y: int) -> None:
    local = _load_local_config()
    window = local.setdefault("window", {})
    window["x"] = x
    window["y"] = y
    _save_local_config(local)


def save_preferences(
    *,
    last_topic_id: str | None = None,
    include_screenshot: bool | None = None,
    in_combat: bool | None = None,
    tts_enabled: bool | None = None,
    soft_nudge_enabled: bool | None = None,
) -> None:
    local = _load_local_config()
    prefs = local.setdefault("preferences", {})
    if last_topic_id is not None:
        prefs["last_topic_id"] = last_topic_id
    if include_screenshot is not None:
        prefs["include_screenshot"] = include_screenshot
    if in_combat is not None:
        prefs["in_combat"] = in_combat
    if tts_enabled is not None:
        prefs["tts_enabled"] = tts_enabled
    if soft_nudge_enabled is not None:
        prefs["soft_nudge_enabled"] = soft_nudge_enabled
    _save_local_config(local)
