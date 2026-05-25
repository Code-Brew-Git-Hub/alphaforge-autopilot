from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from alphaforge.ai.fallback import NoLLMFallback
from alphaforge.ai.llm_budget_guard import LLMBudgetGuard
from alphaforge.ai.low_balance_llm import LowBalanceLLMConfig
from alphaforge.ai.polza_client import PolzaClient
from alphaforge.core.schemas import LLMResult
from alphaforge.market.session_state import TradingSessionStateMachine

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _ActiveLLMRoute:
    provider: str
    client: PolzaClient
    uses_polza_balance: bool
    reason: str = ""


class LLMProviderRouter:
    def __init__(
        self,
        enabled: bool = False,
        provider: str = "polza",
        budget_guard: LLMBudgetGuard | None = None,
        polza_client: PolzaClient | None = None,
        openrouter_client: PolzaClient | None = None,
        low_balance_llm: LowBalanceLLMConfig | None = None,
        low_balance_client: PolzaClient | None = None,
        estimated_cost_rub: float = 1.0,
        session_sm: TradingSessionStateMachine | None = None,
    ) -> None:
        self.enabled = enabled
        self.primary_provider = provider
        self.budget_guard = budget_guard or LLMBudgetGuard()
        self.fallback = NoLLMFallback()
        self.polza = polza_client or PolzaClient()
        self.openrouter = openrouter_client
        self.low_balance_llm = low_balance_llm or LowBalanceLLMConfig()
        self.low_balance_client = low_balance_client
        self.estimated_cost_rub = estimated_cost_rub
        self._session_sm = session_sm or TradingSessionStateMachine()
        self._last_route_reason = ""

    def _resolve_route(self) -> _ActiveLLMRoute:
        cfg = self.low_balance_llm
        balance = self.budget_guard.current_balance_rub()
        if (
            cfg.enabled
            and self.low_balance_client is not None
            and self.primary_provider == "polza"
            and balance is not None
            and balance < cfg.threshold_rub
        ):
            reason = (
                f"Polza balance {balance:.2f} RUB < {cfg.threshold_rub:.2f} RUB "
                f"→ {cfg.provider}/{cfg.model}"
            )
            if self._last_route_reason != reason:
                logger.info(reason)
            self._last_route_reason = reason
            return _ActiveLLMRoute(
                provider=cfg.provider,
                client=self.low_balance_client,
                uses_polza_balance=False,
                reason=reason,
            )

        if self.primary_provider == "openrouter":
            client = self.openrouter
            if client is None:
                return _ActiveLLMRoute("openrouter", self.polza, False, reason="OpenRouter not configured")
            return _ActiveLLMRoute("openrouter", client, False, reason="primary provider openrouter")

        self._last_route_reason = "primary provider polza"
        return _ActiveLLMRoute("polza", self.polza, uses_polza_balance=True, reason=self._last_route_reason)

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

        route = self._resolve_route()
        if route.uses_polza_balance:
            budget = self.budget_guard.can_call(cost)
            if not budget.allow_call:
                return self.fallback.result(task_type, budget.reason)
        elif not route.client.api_key:
            return self.fallback.result(
                task_type,
                f"Low-balance LLM {route.provider} not configured (missing API key)",
            )

        result = route.client.complete(prompt, task_type=task_type)
        if result.provider != route.provider:
            result = result.model_copy(update={"provider": route.provider})
        if route.reason:
            meta = dict(result.metadata or {})
            meta["route_reason"] = route.reason
            result = result.model_copy(update={"metadata": meta})

        if not result.success:
            return self.fallback.result(task_type, result.error or "Provider failed")

        if route.uses_polza_balance:
            self.budget_guard.record(cost)
        else:
            self.budget_guard.current_balance_rub(force=True)
        return result
