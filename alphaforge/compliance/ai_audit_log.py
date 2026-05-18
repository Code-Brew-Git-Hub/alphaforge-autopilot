from __future__ import annotations

from alphaforge.core.schemas import LLMResult
from alphaforge.memory.storage import Storage


class AIAuditLog:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.path = storage.logs_dir / "ai_audit.jsonl"

    def record(self, result: LLMResult, prompt_summary: str = "") -> None:
        payload = result.model_dump(mode="json")
        payload["prompt_summary"] = prompt_summary[:500]
        self.storage.append_jsonl(self.path, payload)
