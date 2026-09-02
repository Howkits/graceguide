#!/usr/bin/env python3
"""Persona post-process: catchphrases allowed, never dominant."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.llm.generator import _post_process, reset_catchphrase_state


def _assert(cond: bool, message: str) -> None:
    if not cond:
        raise SystemExit(message)


def main() -> int:
    reset_catchphrase_state()
    useful = _post_process("半神是玛丽卡之子，持有大卢恩。嘻嘻，裂了就是裂了。")
    _assert("半神" in useful or "大卢恩" in useful or "玛丽卡" in useful, f"lost lore: {useful}")
    _assert(useful.index("半神") < useful.find("嘻嘻") if "嘻嘻" in useful else True, f"catchphrase before info: {useful}")

    reset_catchphrase_state()
    first_ok = _post_process("嘻嘻结晶人。半神是玛丽卡之子，持有大卢恩。")
    _assert(not first_ok.startswith("嘻嘻"), f"opener still catchphrase: {first_ok}")
    _assert("半神" in first_ok or "玛丽卡" in first_ok, f"missing explanation: {first_ok}")

    reset_catchphrase_state()
    combat = _post_process("看见小跳就后滚。嘻嘻我一定要活下去。", in_combat=True)
    _assert("嘻嘻" not in combat, f"combat still has catchphrase: {combat}")
    _assert("后滚" in combat, f"combat lost advice: {combat}")

    reset_catchphrase_state()
    dense = _post_process("半神握着大卢恩。嘻嘻结晶人寄了轮椅逃课。")
    meme_hits = sum(1 for word in ("嘻嘻", "结晶人", "寄了", "轮椅", "逃课") if word in dense)
    _assert(meme_hits <= 1, f"too many catchphrases: {dense}")

    print("persona post-process checks passed")
    print("  useful:", useful)
    print("  first:", first_ok)
    print("  combat:", combat)
    print("  dense:", dense)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
