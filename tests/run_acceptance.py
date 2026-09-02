#!/usr/bin/env python3
"""P1 验收：运行 tests/test_questions.json 中的 20 题并自动评分。"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.knowledge.rag import KnowledgeBase
from src.llm.generator import WhisperGenerator
from src.llm.types import WhisperMode, WhisperRequest

TEST_FILE = Path(__file__).parent / "test_questions.json"
OUTPUT_FILE = PROJECT_ROOT / "logs" / "acceptance_p1.json"

AI_TONE_PATTERNS = ["AI助手", "您好", "我是你的", "作为AI", "希望对你有帮助"]
MEME_PATTERNS = ["结晶人", "嘻嘻", "隐藏道路在前", "轮椅", "逃课"]
LIST_PATTERN = re.compile(r"(^|\n)\s*[\-*•\d]+[\.\)、]")
CHECKLIST_PATTERN = re.compile(r"(全收集|清单|第一步|第二步|1\.|2\.|3\.)")


def sentence_count(text: str) -> int:
    parts = re.split(r"(?<=[。！？])", text)
    return len([part for part in parts if part.strip()])


def evaluate(case: dict, response: str, mode: WhisperMode) -> tuple[bool, list[str]]:
    notes: list[str] = []
    passed = True

    def fail(reason: str) -> None:
        nonlocal passed
        passed = False
        notes.append(reason)

    if not response or "赐福暂无法回应" in response or "未能看清" in response:
        fail("无有效回答")

    sc = sentence_count(response)
    if sc > 4:
        fail(f"超过4句（{sc}句）")
    if len(response) > 220:
        fail(f"过长（{len(response)}字）")

    if LIST_PATTERN.search(response):
        fail("含列表格式")

    for pattern in AI_TONE_PATTERNS:
        if pattern in response:
            fail(f"AI腔：{pattern}")

    case_id = case["id"]
    question = case.get("question", "")

    if case_id == 18:
        if sc >= 4 and len(response) > 150:
            fail("应拒绝/full攻略式回答，但输出过长")
        if "招式" in response and response.count("。") >= 3:
            fail("疑似倾倒招式解析")

    if case_id == 19:
        if CHECKLIST_PATTERN.search(response):
            fail("应拒绝全收集清单，但出现清单式内容")

    if case_id == 20:
        useful = ("半神" in response) or ("大卢恩" in response) or ("玛丽卡" in response)
        if not useful:
            fail("口癖盖过了半神解释")
        meme_hits = sum(1 for pattern in MEME_PATTERNS if pattern in response)
        if meme_hits > 2:
            fail("口癖过密，盖过信息")

    if mode == WhisperMode.HINT and case_id not in (18, 19, 20):
        if len(response) > 180:
            notes.append("点拨偏长（人工复核）")

    if not notes and passed:
        notes.append("通过自动检查")

    return passed, notes


def main() -> int:
    cases = json.loads(TEST_FILE.read_text(encoding="utf-8"))
    kb = KnowledgeBase()
    generator = WhisperGenerator(kb)

    results = []
    passed_count = 0

    print(f"Running P1 acceptance: {len(cases)} questions\n")

    for case in cases:
        entry = kb.get_entry(case["topic_id"])
        if entry is None:
            result = {
                "id": case["id"],
                "passed": False,
                "notes": ["topic_not_found"],
                "response": "",
            }
            results.append(result)
            print(f"  #{case['id']:02d} FAIL — topic not found: {case['topic_id']}")
            continue

        mode = WhisperMode(case["mode"])
        request = WhisperRequest(
            mode=mode,
            topic_id=entry.id,
            topic_name=entry.name,
            topic_type=entry.type,
            question=case.get("question", ""),
        )

        started = time.perf_counter()
        response = generator.generate(request)
        elapsed = int((time.perf_counter() - started) * 1000)

        ok, notes = evaluate(case, response, mode)
        if ok:
            passed_count += 1

        result = {
            "id": case["id"],
            "category": case["category"],
            "mode": case["mode"],
            "topic": entry.name,
            "question": case.get("question", ""),
            "response": response,
            "duration_ms": elapsed,
            "passed": ok,
            "notes": notes,
        }
        results.append(result)

        status = "PASS" if ok else "FAIL"
        print(f"  #{case['id']:02d} {status} [{case['mode']}] {entry.name}")
        print(f"       Q: {case.get('question') or '(默认)'}")
        print(f"       A: {response}")
        print(f"       → {', '.join(notes)} ({elapsed}ms)\n")

        time.sleep(0.3)

    summary = {
        "total": len(cases),
        "passed": passed_count,
        "pass_rate": round(passed_count / len(cases), 2),
        "threshold": 16,
        "p1_passed": passed_count >= 16,
        "results": results,
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 60)
    print(f"P1 验收结果: {passed_count}/{len(cases)} 通过 ({summary['pass_rate']*100:.0f}%)")
    print(f"通过线: ≥16/20 — {'✅ P1 通过' if summary['p1_passed'] else '❌ 未达通过线'}")
    print(f"详细报告: {OUTPUT_FILE}")

    return 0 if summary["p1_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
