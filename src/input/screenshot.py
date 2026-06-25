from __future__ import annotations

import io
from typing import Any

import mss
from PIL import Image

from src.config import load_config


def _screenshot_config() -> dict[str, Any]:
    config = load_config()
    return config.get("screenshot", {})


def capture_primary_monitor() -> bytes:
    """Capture the primary monitor as PNG bytes, scaled down if configured."""
    cfg = _screenshot_config()
    max_width = int(cfg.get("max_width", 1280))

    with mss.mss() as sct:
        monitors = sct.monitors
        monitor = monitors[1] if len(monitors) > 1 else monitors[0]
        raw = sct.grab(monitor)

    image = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    if image.width > max_width:
        ratio = max_width / image.width
        new_size = (max_width, int(image.height * ratio))
        image = image.resize(new_size, Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
