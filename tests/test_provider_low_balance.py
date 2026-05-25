from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

from alphaforge.ai.llm_budget_guard import LLMBudgetGuard
from alphaforge.ai.low_balance_llm import LowBalanceLLMConfig
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.core.schemas import LLMResult


def _ok_result(*, provider: str = "polza") -> LLMResult:
    return LLMResult(
        provider=provider,
        model="test",
        task_type="trading_decision",
        success=True,
        content='{"action":"HOLD","quantity":0,"reason":"t","confidence":0.5}',
    )


def test_router_switches_to_low_balance_llm_when_polza_below_threshold():
    polza = MagicMock()
    polza.complete.return_value = _ok_result(provider="polza")
    alt = MagicMock()
    alt.api_key = "alt-key"
    alt.complete.return_value = _ok_result(provider="openrouter")

    guard = LLMBudgetGuard(balance_fetcher=lambda: (250.0, None), balance_refresh_seconds=60.0)
    router = LLMProviderRouter(
        enabled=True,
        provider="polza",
        budget_guard=guard,
        polza_client=polza,
        low_balance_llm=LowBalanceLLMConfig(enabled=True, threshold_rub=300.0, provider="openrouter"),
        low_balance_client=alt,
    )
    open_session = datetime(2026, 5, 24, 8, 0, tzinfo=timezone.utc)
    result = router.complete("hello", task_type="trading_decision", now=open_session)

    alt.complete.assert_called_once()
    polza.complete.assert_not_called()
    assert result.provider == "openrouter"
    assert "250.00" in (result.metadata or {}).get("route_reason", "")


def test_router_uses_polza_when_balance_above_threshold():
    polza = MagicMock()
    polza.complete.return_value = _ok_result(provider="polza")
    alt = MagicMock()
    alt.api_key = "alt-key"

    guard = LLMBudgetGuard(balance_fetcher=lambda: (500.0, None), balance_refresh_seconds=60.0)
    router = LLMProviderRouter(
        enabled=True,
        provider="polza",
        budget_guard=guard,
        polza_client=polza,
        low_balance_llm=LowBalanceLLMConfig(enabled=True, threshold_rub=300.0),
        low_balance_client=alt,
    )
    open_session = datetime(2026, 5, 24, 8, 0, tzinfo=timezone.utc)
    router.complete("hello", task_type="trading_decision", now=open_session)

    polza.complete.assert_called_once()
    alt.complete.assert_not_called()
