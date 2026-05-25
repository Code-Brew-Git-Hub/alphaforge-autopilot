import json

from alphaforge.ai.trading_advisor import LLMTradingAdvisor
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.core.schemas import (
    CouncilDecision,
    LLMResult,
    Opportunity,
    PortfolioState,
    RiskMode,
    TradeAction,
    TurnoverState,
)


class _StubRouter(LLMProviderRouter):
    def __init__(self, content: str) -> None:
        super().__init__(enabled=True)
        self._content = content

    def complete(self, prompt: str, task_type: str, estimated_cost_rub: float | None = None) -> LLMResult:
        return LLMResult(
            provider="stub",
            model="test",
            task_type=task_type,
            success=True,
            content=self._content,
        )


def _sample_opportunity() -> Opportunity:
    return Opportunity(
        symbol="SBER",
        action_candidate=TradeAction.BUY,
        alpha_score=72.0,
        capital_preservation_score=80.0,
        risk_reward=2.0,
        reasons=["test"],
    )


def test_trading_advisor_parses_buy_json():
    payload = json.dumps(
        {
            "action": "BUY",
            "symbol": "SBER",
            "quantity": 10,
            "reason": "momentum",
            "confidence": 0.8,
        }
    )
    advisor = LLMTradingAdvisor(_StubRouter(payload))
    portfolio = PortfolioState(cash=1_000_000, total_value=1_000_000, positions=[])
    decision, result = advisor.decide(
        cycle_id="c1",
        portfolio=portfolio,
        opportunities=[_sample_opportunity()],
        council_decisions=[],
        latest_prices={"SBER": 250.0},
        allowed_symbols=["SBER"],
        risk_mode=RiskMode.NORMAL,
        daily_drawdown=0.0,
        portfolio_heat=20.0,
        turnover_state=TurnoverState(target_rub=10_000_000),
    )
    assert result.success
    assert decision is not None
    assert decision.action == TradeAction.BUY
    assert decision.symbol == "SBER"
    assert decision.quantity == 10


def test_trading_advisor_parses_lowercase_action():
    payload = json.dumps(
        {"action": "buy", "symbol": "SBER", "quantity": 5, "reason": "x", "confidence": 0.6}
    )
    advisor = LLMTradingAdvisor(_StubRouter(payload))
    portfolio = PortfolioState(cash=1_000_000, total_value=1_000_000, positions=[])
    decision, _ = advisor.decide(
        cycle_id="c1",
        portfolio=portfolio,
        opportunities=[_sample_opportunity()],
        council_decisions=[],
        latest_prices={"SBER": 250.0},
        allowed_symbols=["SBER"],
        risk_mode=RiskMode.NORMAL,
        daily_drawdown=0.0,
        portfolio_heat=0.0,
        turnover_state=TurnoverState(),
    )
    assert decision is not None
    assert decision.action == TradeAction.BUY


def test_trading_advisor_caps_oversized_buy_quantity():
    payload = json.dumps(
        {"action": "BUY", "symbol": "LKOH", "quantity": 5000, "reason": "big", "confidence": 0.9}
    )
    advisor = LLMTradingAdvisor(_StubRouter(payload))
    portfolio = PortfolioState(cash=100_000, total_value=1_000_000, positions=[])
    decision, _ = advisor.decide(
        cycle_id="c1",
        portfolio=portfolio,
        opportunities=[_sample_opportunity()],
        council_decisions=[],
        latest_prices={"LKOH": 5000.0},
        allowed_symbols=["LKOH"],
        risk_mode=RiskMode.NORMAL,
        daily_drawdown=0.0,
        portfolio_heat=0.0,
        turnover_state=TurnoverState(),
        max_position_size=0.20,
    )
    assert decision is not None
    assert decision.action == TradeAction.BUY
    assert decision.quantity == 20


def test_trading_advisor_invalid_symbol_becomes_hold():
    payload = json.dumps(
        {"action": "BUY", "symbol": "FAKE", "quantity": 5, "reason": "x", "confidence": 0.5}
    )
    advisor = LLMTradingAdvisor(_StubRouter(payload))
    portfolio = PortfolioState(cash=1_000_000, total_value=1_000_000, positions=[])
    decision, _ = advisor.decide(
        cycle_id="c1",
        portfolio=portfolio,
        opportunities=[],
        council_decisions=[],
        latest_prices={},
        allowed_symbols=["SBER"],
        risk_mode=RiskMode.NORMAL,
        daily_drawdown=0.0,
        portfolio_heat=0.0,
        turnover_state=TurnoverState(),
    )
    assert decision is not None
    assert decision.action == TradeAction.HOLD
