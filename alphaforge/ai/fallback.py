from __future__ import annotations

from alphaforge.core.schemas import LLMResult


class NoLLMFallback:
    def result(self, task_type: str, reason: str = "LLM disabled or unavailable") -> LLMResult:
        return LLMResult(
            provider="fallback",
            model="deterministic-template",
            task_type=task_type,
            success=True,
            content=f"Fallback explanation: {reason}",
            fallback_used=True,
            metadata={"reason": reason},
        )
