from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class WhisperMode(str, Enum):
    HINT = "hint"
    EXPLAIN = "explain"
    RESCUE = "rescue"


MODE_LABELS = {
    WhisperMode.HINT: "点拨",
    WhisperMode.EXPLAIN: "解释",
    WhisperMode.RESCUE: "救急",
}

SPOILER_LEVELS = {
    WhisperMode.HINT: "L0 — 点拨：只给观察方向，不给具体名称、坐标、隐藏路线",
    WhisperMode.EXPLAIN: "L1 — 解释：解释名词/机制，不展开未触发剧情",
    WhisperMode.RESCUE: "L2 — 救急：可给明确下一步，仍禁止完整流程攻略",
}


@dataclass
class WhisperRequest:
    mode: WhisperMode
    topic_id: str
    topic_name: str
    topic_type: str
    question: str = ""
    include_screenshot: bool = False
    in_combat: bool = False
    screenshot_png: bytes | None = None
