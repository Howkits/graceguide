from __future__ import annotations

import re
import time
from typing import Any

from src.config import load_config
from src.knowledge.rag import KnowledgeBase
from src.llm.client import DeepSeekClient
from src.llm.prompts import build_system_prompt, build_user_prompt
from src.llm.types import WhisperRequest
from src.logging.whisper_log import log_whisper_session, sanitize_llm_config

MAX_SENTENCES = 4
COMBAT_MAX_SENTENCES = 2
CATCHPHRASE_INTERVAL = 3

CATCHPHRASES = (
    "我一定要活下去",
    "隐藏道路在前",
    "结晶人",
    "嘻嘻",
    "寄了",
    "轮椅",
    "逃课",
)

_AI_OPENERS = (
    r"^(您好[！!，,。]?\s*)",
    r"^(你好[！!，,。]?\s*)",
    r"^(作为(?:一名)?AI(?:助手)?[，,：:。]?\s*)",
    r"^(我是(?:你的)?(?:AI)?助手[，,：:。]?\s*)",
    r"^(根据您的(?:描述|问题)[，,：:。]?\s*)",
    r"^(希望对你有帮助[！!。]?\s*)",
    r"^(赐福低语[…\.．]{0,6}\s*)",
)

_replies_since_catchphrase = CATCHPHRASE_INTERVAL


def reset_catchphrase_state() -> None:
    global _replies_since_catchphrase
    _replies_since_catchphrase = CATCHPHRASE_INTERVAL


def _catchphrase_hits(text: str) -> list[str]:
    return [phrase for phrase in CATCHPHRASES if phrase in text]


def _strip_catchphrases(text: str) -> str:
    cleaned = text
    for phrase in CATCHPHRASES:
        cleaned = cleaned.replace(phrase, "")
    cleaned = re.sub(r"[，,]{2,}", "，", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    cleaned = cleaned.strip(" ，,")
    if cleaned in {"。", "！", "？", ".", "!", "?"}:
        return ""
    return cleaned


def _keep_first_catchphrase(sentences: list[str]) -> list[str]:
    kept = False
    result: list[str] = []
    for sentence in sentences:
        hits = _catchphrase_hits(sentence)
        if not hits:
            result.append(sentence)
            continue
        if kept:
            stripped = _strip_catchphrases(sentence)
            if stripped:
                result.append(stripped if stripped.endswith(("。", "！", "？")) else stripped)
            continue
        # Keep only the first catchphrase in this sentence
        first = hits[0]
        stripped = sentence
        for phrase in CATCHPHRASES:
            if phrase == first:
                continue
            stripped = stripped.replace(phrase, "")
        stripped = re.sub(r"[，,]{2,}", "，", stripped).strip(" ，,")
        if stripped:
            result.append(stripped)
        kept = True
    return result


def _limit_catchphrases(sentences: list[str], *, in_combat: bool) -> list[str]:
    global _replies_since_catchphrase
    joined = "".join(sentences)
    hits = _catchphrase_hits(joined)

    if in_combat and hits:
        limited = [_strip_catchphrases(s) for s in sentences]
        _replies_since_catchphrase += 1
        return [s for s in limited if s]

    if not hits:
        _replies_since_catchphrase += 1
        return sentences

    if _replies_since_catchphrase < CATCHPHRASE_INTERVAL:
        limited = [_strip_catchphrases(s) for s in sentences]
        _replies_since_catchphrase += 1
        return [s for s in limited if s]

    _replies_since_catchphrase = 0
    return _keep_first_catchphrase(sentences)


def _post_process(text: str, *, in_combat: bool = False) -> str:
    max_sentences = COMBAT_MAX_SENTENCES if in_combat else MAX_SENTENCES
    cleaned = text.replace("```", "").strip()
    for pattern in _AI_OPENERS:
        cleaned = re.sub(pattern, "", cleaned)
    cleaned = re.sub(r"^[\-*•\d]+[\.\)、]\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\n+", " ", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()

    parts = re.split(r"(?<=[。！？])", cleaned)
    sentences = [part.strip() for part in parts if part.strip()]
    if not sentences:
        return "此处赐福未能看清，不妨再试一次。"

    # First sentence must stay useful: strip catchphrases from it if it has little else
    first_hits = _catchphrase_hits(sentences[0])
    if first_hits:
        stripped_first = _strip_catchphrases(sentences[0])
        if len(stripped_first) < 8 and len(sentences) > 1:
            sentences = sentences[1:] + sentences[:1]
        elif stripped_first:
            sentences[0] = stripped_first if stripped_first.endswith(("。", "！", "？")) else stripped_first + "。"

    sentences = _limit_catchphrases(sentences, in_combat=in_combat)
    sentences = [s for s in sentences if s]
    if len(sentences) > max_sentences:
        sentences = sentences[:max_sentences]
    joined = "".join(sentences) if sentences else "此处赐福未能看清，不妨再试一次。"
    joined = re.sub(r"[。]{2,}", "。", joined)
    return joined


class WhisperGenerator:
    def __init__(self, knowledge: KnowledgeBase | None = None) -> None:
        self._knowledge = knowledge or KnowledgeBase()
        self._client: DeepSeekClient | None = None

    def _get_client(self) -> DeepSeekClient:
        if self._client is None:
            self._client = DeepSeekClient()
        return self._client

    def _log_session(
        self,
        request: WhisperRequest,
        *,
        status: str,
        response: str,
        duration_ms: int,
        rag_context: str = "",
        raw_response: str = "",
        error: str = "",
    ) -> None:
        config = load_config()
        log_whisper_session(
            {
                "status": status,
                "request": {
                    "mode": request.mode.value,
                    "topic_id": request.topic_id,
                    "topic_name": request.topic_name,
                    "topic_type": request.topic_type,
                    "question": request.question,
                    "include_screenshot": request.include_screenshot,
                    "in_combat": request.in_combat,
                    "has_screenshot": request.screenshot_png is not None,
                },
                "llm": sanitize_llm_config(config.get("llm", {})),
                "rag_context": rag_context,
                "raw_response": raw_response,
                "response": response,
                "duration_ms": duration_ms,
                "error": error,
            }
        )

    def generate(self, request: WhisperRequest) -> str:
        started = time.perf_counter()
        entry = self._knowledge.get_entry(request.topic_id)
        if entry is None:
            response = "此处赐福未能看清，不妨再试一次。"
            self._log_session(
                request,
                status="not_found",
                response=response,
                duration_ms=int((time.perf_counter() - started) * 1000),
                error="topic_not_found",
            )
            return response

        context = self._knowledge.build_context(entry, request.mode, request.question)
        system_prompt = build_system_prompt(request.mode, in_combat=request.in_combat)
        has_screenshot = request.screenshot_png is not None
        user_prompt = build_user_prompt(request, context, has_screenshot=has_screenshot)

        config = load_config()
        max_tokens = int(config.get("llm", {}).get("max_tokens", 120))
        if request.in_combat:
            max_tokens = min(max_tokens, 80)

        try:
            raw = self._get_client().complete(
                system_prompt,
                user_prompt,
                image_png=request.screenshot_png,
                max_tokens=max_tokens,
            )
        except ValueError as exc:
            response = str(exc)
            self._log_session(
                request,
                status="config_error",
                response=response,
                duration_ms=int((time.perf_counter() - started) * 1000),
                rag_context=context,
                error=response,
            )
            return response
        except Exception as exc:
            response = "赐福暂无法回应，请稍后再试。"
            self._log_session(
                request,
                status="error",
                response=response,
                duration_ms=int((time.perf_counter() - started) * 1000),
                rag_context=context,
                error=str(exc),
            )
            return response

        final = _post_process(raw, in_combat=request.in_combat)
        self._log_session(
            request,
            status="ok",
            response=final,
            duration_ms=int((time.perf_counter() - started) * 1000),
            rag_context=context,
            raw_response=raw,
        )
        return final
