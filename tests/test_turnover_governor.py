from alphaforge.competition.turnover_governor import TurnoverGovernor
from alphaforge.core.schemas import OrderResult, OrderSide, OrderStatus, RiskMode


def test_turnover_updates_from_filled_order():
    governor = TurnoverGovernor(target_rub=10_000)
    order = OrderResult(client_order_id="1", symbol="SBER", side=OrderSide.BUY, requested_quantity=10, filled_quantity=10, avg_fill_price=100, status=OrderStatus.FILLED)
    state = governor.update_from_order(order)
    assert state.current_rub == 1000
    assert state.progress == 0.1


def test_turnover_mode_hint_does_not_force_risk_when_drawdown_bad():
    governor = TurnoverGovernor(target_rub=10_000_000)
    mode, reason = governor.mode_hint(days_left=2, portfolio_heat=40, daily_drawdown=-0.03)
    assert mode == RiskMode.DEFENSE
    assert "risk" in reason.lower()
