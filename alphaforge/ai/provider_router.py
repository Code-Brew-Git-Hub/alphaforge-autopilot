from __future__ import annotations

import logging
from datetime import datetime

from alphaforge.ai.fallback import NoLLMFallback
from alphaforge.ai.llm_budget_guard import LLMBudgetGuard
from alphaforge.ai.polza_client import PolzaClient
from alphaforge.core.schemas import LLMResult
from alphaforge.market.session_state import TradingSessionStateMachine

logger = logging.getLogger(__name__)


class LLMProviderRouter:
    def __init__(
        self,
        enabled: bool = False,
        provider: str = "polza",
        budget_guard: LLMBudgetGuard | None = None,
        polza_client: PolzaClient | None = None,
        openrouter_client: PolzaClient | None = None,
        estimated_cost_rub: float = 1.0,
        session_sm: TradingSessionStateMachine | None = None,
    ) -> None:
        self.enabled = enabled
        self.provider = provider
        self.budget_guard = budget_guard or LLMBudgetGuard()
        self.fallback = NoLLMFallback()
        self.polza = polza_client or PolzaClient()
        self.openrouter = openrouter_client
        self.estimated_cost_rub = estimated_cost_rub
        self._session_sm = session_sm or TradingSessionStateMachine()

    def complete(
        self,
        prompt: str,
        task_type: str,
        estimated_cost_rub: float | None = None,
        now: datetime | None = None,
    ) -> LLMResult:
        cost = self.estimated_cost_rub if estimated_cost_rub is None else estimated_cost_rub
        if not self.enabled:
            return self.fallback.result(task_type, "LLM disabled by config")
        session = self._session_sm.evaluate(now)
        if not session.allow_new_entries:
            logger.warning(
                "Биржа закрыта (%s): запросы в LLM отправляться не будут",
                session.reason,
            )
            return self.fallback.result(
                task_type,
                f"Биржа закрыта ({session.reason}): запросы в LLM не отправляются",
            )
        budget = self.budget_guard.can_call(cost)
        if not budget.allow_call:
            return self.fallback.result(task_type, budget.reason)
        if self.provider == "polza":
            result = self.polza.complete(prompt, task_type=task_type)
        elif self.provider == "openrouter":
            if self.openrouter is None:
                result = self.fallback.result(task_type, "OpenRouter client not configured")
            else:
                result = self.openrouter.complete(prompt, task_type=task_type)
        else:
            result = self.fallback.result(task_type, f"Unsupported provider: {self.provider}")
        if not result.success:
            return self.fallback.result(task_type, result.error or "Provider failed")
        self.budget_guard.record(cost)
        return result
