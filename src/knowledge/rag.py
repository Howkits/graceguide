from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from src.llm.types import WhisperMode

DATA_DIR = Path(__file__).resolve().parent / "data"


@dataclass
class KnowledgeEntry:
    id: str
    type: str
    name: str
    tags: list[str]
    hint: str
    explain: str
    rescue: str

    @classmethod
    def from_dict(cls, data: dict) -> KnowledgeEntry:
        return cls(
            id=data["id"],
            type=data["type"],
            name=data["name"],
            tags=data.get("tags", []),
            hint=data.get("hint", ""),
            explain=data.get("explain", ""),
            rescue=data.get("rescue", ""),
        )

    def content_for_mode(self, mode: WhisperMode) -> str:
        if mode == WhisperMode.HINT:
            return self.hint
        if mode == WhisperMode.EXPLAIN:
            return self.explain
        return self.rescue


class KnowledgeBase:
    def __init__(self) -> None:
        self._entries: dict[str, KnowledgeEntry] = {}
        self._load_all()

    def _load_all(self) -> None:
        for filename in ("bosses.json", "regions.json", "terms.json"):
            path = DATA_DIR / filename
            if not path.exists():
                continue
            with path.open(encoding="utf-8") as handle:
                items = json.load(handle)
            for item in items:
                entry = KnowledgeEntry.from_dict(item)
                self._entries[entry.id] = entry

    def list_topics(self) -> list[KnowledgeEntry]:
        order = {"boss": 0, "region": 1, "term": 2}
        return sorted(
            self._entries.values(),
            key=lambda entry: (order.get(entry.type, 9), entry.name),
        )

    def get_entry(self, entry_id: str) -> KnowledgeEntry | None:
        return self._entries.get(entry_id)

    def search(self, query: str, limit: int = 3) -> list[KnowledgeEntry]:
        if not query.strip():
            return []

        query_lower = query.lower()
        scored: list[tuple[int, KnowledgeEntry]] = []

        for entry in self._entries.values():
            score = 0
            if query_lower in entry.name.lower():
                score += 10
            if query_lower in entry.id.lower():
                score += 5
            for tag in entry.tags:
                if query_lower in tag.lower():
                    score += 3
            for field in (entry.hint, entry.explain, entry.rescue):
                if query_lower in field.lower():
                    score += 1
            if score > 0:
                scored.append((score, entry))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [entry for _, entry in scored[:limit]]

    def build_context(self, entry: KnowledgeEntry, mode: WhisperMode, question: str) -> str:
        parts = [
            f"名称：{entry.name}",
            f"类型：{entry.type}",
            f"标签：{', '.join(entry.tags)}",
            f"基础指引（{mode.value}）：{entry.content_for_mode(mode)}",
        ]

        related = self.search(question, limit=2)
        related = [item for item in related if item.id != entry.id]
        if related:
            parts.append("相关补充：")
            for item in related:
                parts.append(f"- {item.name}：{item.content_for_mode(mode)}")

        return "\n".join(parts)
