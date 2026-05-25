from __future__ import annotations

from unittest.mock import MagicMock, patch

import httpx

from alphaforge.ai.llm_budget_guard import LLMBudgetGuard
from alphaforge.ai.polza_client import PolzaClient, PolzaClientConfig, parse_balance_amount


def test_parse_balance_amount():
    assert parse_balance_amount({"amount": "1250.50"}) == 1250.5
    assert parse_balance_amount({"amount": 9.28}) == 9.28
    assert parse_balance_amount({}) is None


def test_budget_guard_uses_polza_balance():
    calls = {"n": 0}

    def fetch() -> tuple[float | None, str | None]:
        calls["n"] += 1
        return 42.0, None

    guard = LLMBudgetGuard(
        budget_limit_rub=6000.0,
        balance_fetcher=fetch,
        balance_refresh_seconds=60.0,
        min_balance_rub=1.0,
    )
    first = guard.can_call(2.0)
    second = guard.can_call(2.0)

    assert first.allow_call is True
    assert first.remaining_rub == 42.0
    assert second.allow_call is True
    assert calls["n"] == 1


def test_budget_guard_blocks_low_polza_balance():
    guard = LLMBudgetGuard(
        balance_fetcher=lambda: (0.5, None),
        min_balance_rub=1.0,
    )
    state = guard.can_call(2.0)
    assert state.allow_call is False
    assert "Polza balance" in state.reason


def test_budget_guard_fallback_when_balance_unavailable():
    guard = LLMBudgetGuard(budget_limit_rub=10.0, balance_fetcher=lambda: (None, "timeout"))
    assert guard.can_call(3.0).allow_call is True
    guard.record(4.0)
    guard.record(4.0)
    assert guard.can_call(3.0).allow_call is False


@patch("httpx.Client")
def test_polza_fetch_balance_rub(mock_client_cls: MagicMock) -> None:
    response = MagicMock()
    response.json.return_value = {"amount": "99.5"}
    response.raise_for_status = MagicMock()

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = response
    mock_client_cls.return_value = mock_client

    client = PolzaClient(PolzaClientConfig())
    client.api_key = "test-key"
    balance, err = client.fetch_balance_rub()

    assert err is None
    assert balance == 99.5
    mock_client.get.assert_called_once()
