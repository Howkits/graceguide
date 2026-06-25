from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import load_config, PROJECT_ROOT

_lock = threading.Lock()


def _logs_dir() -> Path:
    config = load_config()
    logging_cfg = config.get("logging", {})
    directory = logging_cfg.get("directory", "logs")
    path = PROJECT_ROOT / directory
    path.mkdir(parents=True, exist_ok=True)
    return path


def _log_file() -> Path:
    return _logs_dir() / "whispers.jsonl"


def is_logging_enabled() -> bool:
    config = load_config()
    return bool(config.get("logging", {}).get("enabled", True))


def sanitize_llm_config(llm: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": llm.get("provider"),
        "model": llm.get("model"),
        "base_url": llm.get("base_url"),
        "max_tokens": llm.get("max_tokens"),
        "temperature": llm.get("temperature"),
        "vision_enabled": llm.get("vision_enabled"),
    }


def log_whisper_session(record: dict[str, Any]) -> None:
    if not is_logging_enabled():
        return

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **record,
    }

    with _lock:
        with _log_file().open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_recent_logs(limit: int = 20) -> list[dict[str, Any]]:
    path = _log_file()
    if not path.exists():
        return []

    lines = path.read_text(encoding="utf-8").splitlines()
    records: list[dict[str, Any]] = []
    for line in lines[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records
