from datetime import datetime, timezone
from unittest.mock import MagicMock

from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.market.session_state import SessionPhase, SessionState, TradingSessionStateMachine


def test_llm_router_returns_fallback_when_disabled():
    result = LLMProviderRouter(enabled=False).complete("hello", task_type="decision_explanation")
    assert result.success
    assert result.fallback_used
    assert result.provider == "fallback"


def test_llm_router_skips_polza_when_exchange_closed():
    polza = MagicMock()
    session_sm = TradingSessionStateMachine()
    router = LLMProviderRouter(
        enabled=True,
        polza_client=polza,
        session_sm=session_sm,
    )
    closed = datetime(2026, 5, 24, 20, 0, tzinfo=timezone.utc)  # 23:00 MSK, after hours
    result = router.complete("hello", task_type="trading_decision", now=closed)
    assert result.fallback_used
    assert result.provider == "fallback"
    assert "Биржа закрыта" in (result.metadata or {}).get("reason", "")
    polza.complete.assert_not_called()


def test_llm_router_calls_polza_during_main_session():
    polza = MagicMock()
    polza.complete.return_value = MagicMock(
        success=True,
        content='{"action":"HOLD"}',
        fallback_used=False,
        error=None,
        provider="polza",
        model="test",
        task_type="trading_decision",
        metadata={},
    )
    session_sm = TradingSessionStateMachine()
    router = LLMProviderRouter(
        enabled=True,
        polza_client=polza,
        session_sm=session_sm,
    )
    open_session = datetime(2026, 5, 24, 8, 0, tzinfo=timezone.utc)  # 11:00 MSK, main session
    router.complete("hello", task_type="trading_decision", now=open_session)
    polza.complete.assert_called_once()


def test_session_state_main_session_allows_entries():
    sm = TradingSessionStateMachine()
    main = datetime(2026, 5, 24, 8, 0, tzinfo=timezone.utc)
    session = sm.evaluate(main)
    assert session.phase == SessionPhase.MAIN
    assert session.allow_new_entries is True


def test_session_state_after_hours_blocks_entries():
    sm = TradingSessionStateMachine()
    closed = datetime(2026, 5, 24, 20, 0, tzinfo=timezone.utc)
    session = sm.evaluate(closed)
    assert session.phase == SessionPhase.AFTER_HOURS
    assert session.allow_new_entries is False
