from __future__ import annotations

from datetime import datetime, timezone

from alphaforge.core.schemas import OrderResult, OrderStatus, RiskMode, TurnoverState


class TurnoverGovernor:
    """Tracks required turnover without encouraging artificial wash trading."""

    def __init__(self, target_rub: float = 10_000_000) -> None:
        self.state = TurnoverState(target_rub=target_rub)

    def update_from_order(self, order: OrderResult | None) -> TurnoverState:
        if order and order.status in {OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED} and order.avg_fill_price:
            self.state.current_rub += float(order.avg_fill_price) * float(order.filled_quantity)
            self.state.progress = min(1.0, self.state.current_rub / max(self.state.target_rub, 1.0))
            self.state.updated_at = datetime.now(timezone.utc)
        return self.state

    def required_daily_turnover(self, days_left: float) -> float:
        remaining = max(0.0, self.state.target_rub - self.state.current_rub)
        return remaining / max(days_left, 1.0)

    def mode_hint(self, days_left: float, portfolio_heat: float, daily_drawdown: float) -> tuple[RiskMode, str]:
        required = self.required_daily_turnover(days_left)
        if self.state.progress >= 1.0:
            return RiskMode.NORMAL, "Turnover target completed"
        if daily_drawdown <= -0.02 or portfolio_heat >= 75:
            return RiskMode.DEFENSE, "Turnover behind, but risk is too high; do not force trades"
        if required > 0 and self.state.progress < 0.65:
            return RiskMode.OPPORTUNITY, "Turnover behind schedule; prefer valid rebalance/quality trades"
        return RiskMode.NORMAL, "Turnover progress acceptable"

    def artificial_turnover_warning(self, same_symbol_round_trips: int, avg_holding_minutes: float) -> tuple[bool, str]:
        if same_symbol_round_trips >= 8 and avg_holding_minutes < 5:
            return True, "Похоже на искусственный разгон оборота: много быстрых round-trip по одному активу"
        return False, "PASS"
