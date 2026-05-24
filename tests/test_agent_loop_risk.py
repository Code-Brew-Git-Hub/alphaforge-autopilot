from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from alphaforge.brokers.mock import MockBroker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader
from alphaforge.core.schemas import (
    Opportunity,
    PortfolioState,
    Position,
    TradeAction,
    TradeThesis,
)
from alphaforge.execution.engine import ExecutionEngineConfig
from alphaforge.memory.storage import build_storage


def _main_session_utc() -> datetime:
    return datetime(2026, 5, 24, 8, 0, tzinfo=timezone.utc)  # 11:00 MSK


def _opportunity(symbol: str = "SBER", alpha: float = 80.0) -> Opportunity:
    return Opportunity(
        symbol=symbol,
        action_candidate=TradeAction.BUY,
        alpha_score=alpha,
        capital_preservation_score=70,
        expected_return=0.02,
        risk_reward=2.0,
        thesis=TradeThesis(
            symbol=symbol,
            hypothesis="test",
            invalidation_conditions=[],
            expected_scenario="test",
        ),
        reasons=["test"],
        risk_flags=[],
        blocked=False,
    )


def test_plan_and_check_uses_latest_prices(tmp_path: Path):
    configs = ConfigLoader().load_all()
    storage = build_storage(tmp_path)
    broker = MockBroker(configs["universe"]["assets"])
    loop = AgentLoop(
        broker,
        storage,
        AgentLoopConfig(mode="mock", max_position_size=0.25, max_total_exposure=0.90),
    )
    portfolio = PortfolioState(cash=500_000, total_value=1_000_000, positions=[])
    decision, risk = loop.trade_engine._plan_and_check(
        portfolio,
        [_opportunity()],
        "cycle-test",
        {"SBER": 200.0},
        daily_drawdown=0.0,
        turnover_state=loop.turnover_state,
        as_of=_main_session_utc(),
    )
    assert risk.checks["market_price"] == "PASS"
    assert decision.price == 200.0
    assert decision.quantity >= 1


def test_plan_and_check_rejects_excessive_exposure(tmp_path: Path):
    configs = ConfigLoader().load_all()
    storage = build_storage(tmp_path)
    broker = MockBroker(configs["universe"]["assets"])
    loop = AgentLoop(
        broker,
        storage,
        AgentLoopConfig(
            mode="mock",
            base_position_fraction=0.10,
            max_position_size=0.20,
            max_total_exposure=0.30,
        ),
    )
    portfolio = PortfolioState(
        cash=750_000,
        total_value=1_000_000,
        positions=[
            Position(
                symbol="GAZP",
                quantity=1000,
                avg_price=250,
                market_price=250,
                pnl=0,
                weight=0.25,
            ),
        ],
    )
    decision, risk = loop.trade_engine._plan_and_check(
        portfolio,
        [_opportunity()],
        "cycle-test",
        {"SBER": 100.0},
        daily_drawdown=0.0,
        turnover_state=loop.turnover_state,
        as_of=_main_session_utc(),
    )
    assert risk.approved is False
    assert risk.checks.get("total_exposure") == "FAIL"
    assert decision.action == TradeAction.REJECT


def test_plan_and_check_blocks_execution_safe_mode(tmp_path: Path):
    configs = ConfigLoader().load_all()
    storage = build_storage(tmp_path)
    broker = MockBroker(configs["universe"]["assets"])
    loop = AgentLoop(
        broker,
        storage,
        AgentLoopConfig(mode="mock"),
        execution_config=ExecutionEngineConfig(safe_mode_cooldown_cycles=2),
    )
    loop.execution.safe_mode_remaining_cycles = 2
    portfolio = PortfolioState(cash=500_000, total_value=1_000_000, positions=[])
    decision, risk = loop.trade_engine._plan_and_check(
        portfolio,
        [_opportunity()],
        "cycle-test",
        {"SBER": 100.0},
        daily_drawdown=0.0,
        turnover_state=loop.turnover_state,
        as_of=_main_session_utc(),
    )
    assert decision.action == TradeAction.HOLD
    assert risk.checks.get("execution") == "SAFE_MODE"
