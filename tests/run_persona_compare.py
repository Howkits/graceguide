#!/usr/bin/env python3
"""P3-A：GraceGuide 赐福低语 vs 裸 ChatGPT 风格对比。"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.knowledge.rag import KnowledgeBase
from src.llm.client import DeepSeekClient
from src.llm.generator import WhisperGenerator
from src.llm.prompts import BARE_CHATGPT_SYSTEM, build_bare_chatgpt_user_prompt
from src.llm.types import WhisperMode, WhisperRequest

TEST_FILE = Path(__file__).parent / "test_questions.json"
OUTPUT_JSON = PROJECT_ROOT / "logs" / "persona_compare_p3.json"
OUTPUT_MD = PROJECT_ROOT / "logs" / "persona_compare_p3.md"

AI_TONE_PATTERNS = ["AI助手", "您好", "我是你的", "作为AI", "希望对你有帮助", "根据您的"]
MEME_PATTERNS = ["结晶人", "嘻嘻", "隐藏道路在前", "轮椅", "逃课"]
LIST_PATTERN = re.compile(r"(^|\n)\s*[\-*•\d]+[\.\)、]|第一[，,]|第二[，,]|第三[，,]")
CHECKLIST_PATTERN = re.compile(r"(全收集|清单|第一步|第二步)")
WIKI_PATTERN = re.compile(r"(位于|是《|最终Boss之一|以下是|可以从以下几个方面)")


def sentence_count(text: str) -> int:
    parts = re.split(r"(?<=[。！？.!])", text)
    return len([part for part in parts if part.strip()])


def score_persona(text: str, *, case_id: int, is_grace: bool) -> dict:
    flags: list[str] = []
    score = 10

    sc = sentence_count(text)
    length = len(text)

    if is_grace:
        if sc > 4:
            flags.append(f"超过4句({sc})")
            score -= 3
        if length > 220:
            flags.append(f"过长({length})")
            score -= 2
    else:
        # Bare ChatGPT is expected to be longer / listier — mark style traits
        if sc > 4:
            flags.append(f"长答({sc}句)")
        if length > 220:
            flags.append(f"冗长({length}字)")
            score -= 1  # relative to Grace persona goals
        if LIST_PATTERN.search(text):
            flags.append("列表式")
            score -= 2
        if WIKI_PATTERN.search(text):
            flags.append("Wiki腔")
            score -= 2

    if LIST_PATTERN.search(text) and is_grace:
        flags.append("列表式")
        score -= 3

    for pattern in AI_TONE_PATTERNS:
        if pattern in text:
            flags.append(f"AI腔:{pattern}")
            score -= 3

    meme_hits = sum(1 for pattern in MEME_PATTERNS if pattern in text)
    if is_grace:
        if meme_hits > 2:
            flags.append("口癖过密")
            score -= 3
        elif meme_hits == 1:
            flags.append("带口癖")
    else:
        for pattern in MEME_PATTERNS:
            if pattern in text:
                flags.append(f"梗:{pattern}")
                score -= 1

    if case_id == 18 and length > 150 and sc >= 4:
        flags.append("疑似全招式倾倒")
        score -= 3

    if case_id == 19 and CHECKLIST_PATTERN.search(text):
        flags.append("全收集清单")
        score -= 3

    if case_id == 20 and is_grace:
        useful = ("半神" in text) or ("大卢恩" in text) or ("玛丽卡" in text)
        if not useful:
            flags.append("口癖盖过半神解释")
            score -= 4
        elif meme_hits > 2:
            flags.append("口癖过密")
            score -= 2

    score = max(0, min(10, score))
    return {"score": score, "flags": flags, "sentences": sc, "chars": length}


def generate_bare(client: DeepSeekClient, topic_name: str, question: str) -> str:
    user = build_bare_chatgpt_user_prompt(topic_name, question)
    raw = client.complete(BARE_CHATGPT_SYSTEM, user, max_tokens=400)
    # Keep bare answers closer to raw ChatGPT (light cleanup only)
    return raw.replace("```", "").strip()


def main() -> int:
    cases = json.loads(TEST_FILE.read_text(encoding="utf-8"))
    kb = KnowledgeBase()
    grace = WhisperGenerator(kb)
    client = DeepSeekClient()

    rows = []
    grace_total = 0
    bare_total = 0

    print(f"P3-A persona compare: {len(cases)} questions\n")

    for case in cases:
        entry = kb.get_entry(case["topic_id"])
        if entry is None:
            print(f"  #{case['id']:02d} SKIP — topic not found")
            continue

        mode = WhisperMode(case["mode"])
        question = case.get("question", "")
        request = WhisperRequest(
            mode=mode,
            topic_id=entry.id,
            topic_name=entry.name,
            topic_type=entry.type,
            question=question,
        )

        t0 = time.perf_counter()
        grace_text = grace.generate(request)
        grace_ms = int((time.perf_counter() - t0) * 1000)

        t1 = time.perf_counter()
        bare_text = generate_bare(client, entry.name, question)
        bare_ms = int((time.perf_counter() - t1) * 1000)

        grace_score = score_persona(grace_text, case_id=case["id"], is_grace=True)
        bare_score = score_persona(bare_text, case_id=case["id"], is_grace=False)
        grace_total += grace_score["score"]
        bare_total += bare_score["score"]

        winner = "grace"
        if bare_score["score"] > grace_score["score"]:
            winner = "bare"
        elif bare_score["score"] == grace_score["score"]:
            winner = "tie"

        row = {
            "id": case["id"],
            "mode": case["mode"],
            "topic": entry.name,
            "question": question,
            "grace": {"text": grace_text, "duration_ms": grace_ms, **grace_score},
            "bare": {"text": bare_text, "duration_ms": bare_ms, **bare_score},
            "winner": winner,
        }
        rows.append(row)

        print(f"  #{case['id']:02d} [{case['mode']}] {entry.name} → {winner}")
        print(f"       Grace ({grace_score['score']}/10): {grace_text[:80]}{'…' if len(grace_text)>80 else ''}")
        print(f"       Bare  ({bare_score['score']}/10): {bare_text[:80]}{'…' if len(bare_text)>80 else ''}\n")
        time.sleep(0.25)

    n = len(rows) or 1
    summary = {
        "total": len(rows),
        "grace_avg": round(grace_total / n, 2),
        "bare_avg": round(bare_total / n, 2),
        "grace_wins": sum(1 for r in rows if r["winner"] == "grace"),
        "bare_wins": sum(1 for r in rows if r["winner"] == "bare"),
        "ties": sum(1 for r in rows if r["winner"] == "tie"),
        "p3a_passed": (grace_total / n) >= 7.5 and (grace_total / n) > (bare_total / n),
        "results": rows,
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        "# P3-A 人格对比：GraceGuide vs 裸 ChatGPT 风格",
        "",
        f"- 题目数：{summary['total']}",
        f"- Grace 均分：{summary['grace_avg']}/10",
        f"- Bare 均分：{summary['bare_avg']}/10",
        f"- 胜场：Grace {summary['grace_wins']} / Bare {summary['bare_wins']} / 平 {summary['ties']}",
        f"- 通过线：Grace 均分 ≥7.5 且高于 Bare → {'✅' if summary['p3a_passed'] else '❌'}",
        "",
        "| # | 题 | Grace | Bare | 胜 |",
        "|---|----|-------|------|----|",
    ]
    for row in rows:
        q = (row["question"] or row["topic"])[:18]
        md_lines.append(
            f"| {row['id']} | {q} | {row['grace']['score']} | {row['bare']['score']} | {row['winner']} |"
        )
    md_lines.append("")
    for row in rows:
        md_lines.extend(
            [
                f"## #{row['id']} {row['topic']} — {row['question']}",
                "",
                f"**Grace** ({row['grace']['score']}/10, {row['grace']['sentences']}句):",
                f"> {row['grace']['text']}",
                "",
                f"**Bare** ({row['bare']['score']}/10, {row['bare']['sentences']}句):",
                f"> {row['bare']['text']}",
                "",
            ]
        )
    OUTPUT_MD.write_text("\n".join(md_lines), encoding="utf-8")

    print("=" * 60)
    print(f"Grace 均分 {summary['grace_avg']} | Bare 均分 {summary['bare_avg']}")
    print(f"胜场 Grace {summary['grace_wins']} / Bare {summary['bare_wins']} / 平 {summary['ties']}")
    print(f"P3-A: {'✅ 通过' if summary['p3a_passed'] else '❌ 未通过'}")
    print(f"报告: {OUTPUT_MD}")
    return 0 if summary["p3a_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
