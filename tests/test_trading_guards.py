from alphaforge.core.schemas import RiskConstitution, TradeAction, TradeDecision
from alphaforge.core.schemas import RiskMode
from alphaforge.risk.trading_guards import TradingGuards, strictest_mode


def test_strictest_mode_picks_lockdown():
    assert strictest_mode(RiskMode.NORMAL, RiskMode.LOCKDOWN, RiskMode.OPPORTUNITY) == RiskMode.LOCKDOWN


def test_kill_switch_blocks_buy_not_sell():
    guards = TradingGuards(RiskConstitution())
    buy = TradeDecision(cycle_id="c1", symbol="SBER", action=TradeAction.BUY, quantity=1, price=100.0)
    sell = TradeDecision(cycle_id="c1", symbol="SBER", action=TradeAction.CLOSE, quantity=1, price=100.0)
    buy_report = guards.check_decision(buy, daily_drawdown=-0.04)
    sell_report = guards.check_decision(sell, daily_drawdown=-0.04)
    assert not buy_report.approved
    assert sell_report.approved


def test_overtrading_guard_blocks_after_limit():
    guards = TradingGuards(RiskConstitution(max_trades_per_day=2))
    guards.overtrading.max_trades_per_hour = 2
    guards.record_trade()
    guards.record_trade()
    ok, reason = guards.overtrading.can_trade()
    assert not ok
    assert "лимит" in reason.lower()
