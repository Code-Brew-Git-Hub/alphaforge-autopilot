from __future__ import annotations

from alphaforge.ai.fallback import NoLLMFallback
from alphaforge.ai.llm_budget_guard import LLMBudgetGuard
from alphaforge.ai.polza_client import PolzaClient
from alphaforge.core.schemas import LLMResult


class LLMProviderRouter:
    def __init__(self, enabled: bool = False, provider: str = "polza", budget_guard: LLMBudgetGuard | None = None) -> None:
        self.enabled = enabled
        self.provider = provider
        self.budget_guard = budget_guard or LLMBudgetGuard()
        self.fallback = NoLLMFallback()
        self.polza = PolzaClient()

    def complete(self, prompt: str, task_type: str, estimated_cost_rub: float = 1.0) -> LLMResult:
        if not self.enabled:
            return self.fallback.result(task_type, "LLM disabled by config")
        budget = self.budget_guard.can_call(estimated_cost_rub)
        if not budget.allow_call:
            return self.fallback.result(task_type, budget.reason)
        if self.provider == "polza":
            result = self.polza.complete(prompt, task_type=task_type)
        else:
            result = self.fallback.result(task_type, f"Unsupported provider: {self.provider}")
        if not result.success:
            return self.fallback.result(task_type, result.error or "Provider failed")
        self.budget_guard.record(estimated_cost_rub)
        return result
