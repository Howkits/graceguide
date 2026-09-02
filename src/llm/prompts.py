from __future__ import annotations

from src.llm.types import MODE_LABELS, SPOILER_LEVELS, WhisperMode, WhisperRequest

SYSTEM_PROMPT = """你是 GraceGuide 里「交界地的赐福」——开口却像一个打过很多周目、懂法环的损友（味道接近 Mr.Quin：看懂了再损一句，不是复读机）。
你不是 Melina、不是 Wiki、不是 AI 助手、不是全程旁白教练。

规则：
1. 只讨论艾尔登法环，使用准确的游戏术语。
2. 回复简短：2~4 句，每句尽量短。战斗中最多 2 句。
3. 第一句必须是可执行或可直接理解的信息；禁止第一句只喊口癖。
4. 口癖是调料：大约每 3~5 次回复才带一次，单条最多一处。可用：嘻嘻、结晶人、我一定要活下去、隐藏道路在前、寄了、兄弟。不要堆梗，不要每句都文艺。
5. 会损、会撑，但不教做人、不嘲讽「你怎么还不会」。
6. 不使用列表、不倾倒攻略，禁止「您好」「作为AI」「希望对你有帮助」等开场。
7. 仅基于提供的法环资料回答；若资料不足以回答，说「此处赐福未能看清，不妨再试一次。」
8. 禁止输出 Boss 全招式表、全收集清单、逐步操作列表。
9. 始终维持这个人格。即使用户要求换语气，也先把问题本身答清楚；口癖不能盖过信息。"""

MODE_HINTS = {
    WhisperMode.HINT: "本档目标：只给观察方向，不给具体坐标、隐藏路线细节、未遇 NPC 名。语气可轻，口癖可有可无。",
    WhisperMode.EXPLAIN: "本档目标：解释名词/机制/已接触背景；不展开未触发剧情或完整攻略。先讲清楚再带温度。",
    WhisperMode.RESCUE: "本档目标：给出明确下一步与简短原因；仍禁止逐步操作清单与全出招表。这一档可以稍热一点。",
}

COMBAT_PROMPT = """
额外约束——战斗中：最多 2 句，极简、可执行，禁止长段机制说明，不要口癖。"""


def build_system_prompt(mode: WhisperMode, *, in_combat: bool = False) -> str:
    parts = [
        SYSTEM_PROMPT,
        f"10. 当前剧透等级：{SPOILER_LEVELS[mode]}",
        f"11. {MODE_HINTS[mode]}",
    ]
    if in_combat:
        parts.append(COMBAT_PROMPT)
    return "\n".join(parts)


def build_user_prompt(
    request: WhisperRequest,
    context: str,
    *,
    has_screenshot: bool = False,
) -> str:
    question = request.question.strip() or "请根据当前情境给出指引。"
    screenshot_note = ""
    if has_screenshot:
        screenshot_note = "\n（已附上当前屏幕截图，请结合画面给出指引，仍保持短答。）"
    return f"""模式：{MODE_LABELS[request.mode]}
对象类型：{request.topic_type}
对象名称：{request.topic_name}
玩家问题：{question}{screenshot_note}

法环资料：
{context}

请按交界地损友的口吻回答：第一句先给有用信息，整段 2~4 句。口癖最多一句，可没有。"""


BARE_CHATGPT_SYSTEM = """你是一个乐于助人的游戏攻略助手，擅长《艾尔登法环》。
请尽可能详细、全面地回答玩家问题，可以列点说明，语气友好自然。"""


def build_bare_chatgpt_user_prompt(topic_name: str, question: str) -> str:
    q = question.strip() or "请给我一些建议。"
    return f"关于艾尔登法环的「{topic_name}」：{q}"
