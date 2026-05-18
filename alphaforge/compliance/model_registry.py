from __future__ import annotations

from alphaforge.core.schemas import AIModelRecord


class ModelRegistry:
    def __init__(self) -> None:
        self.records: dict[str, AIModelRecord] = {}

    def register(self, record: AIModelRecord) -> None:
        self.records[f"{record.provider}:{record.model}"] = record

    def get(self, provider: str, model: str) -> AIModelRecord | None:
        return self.records.get(f"{provider}:{model}")

    def all(self) -> list[AIModelRecord]:
        return list(self.records.values())
