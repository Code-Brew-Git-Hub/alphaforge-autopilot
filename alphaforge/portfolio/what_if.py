from __future__ import annotations

from alphaforge.core.schemas import PortfolioState, TradeAction, TradeDecision, WhatIfResult
from alphaforge.portfolio.state import get_position, portfolio_metrics


class WhatIfPortfolioSimulator:
    def simulate(self, portfolio: PortfolioState, decision: TradeDecision, max_total_exposure: float, max_position_size: float) -> WhatIfResult:
        if decision.action not in {TradeAction.BUY, TradeAction.ADD} or not decision.symbol:
            metrics = portfolio_metrics(portfolio)
            return WhatIfResult(
                approved=True,
                projected_cash=portfolio.cash,
                projected_total_exposure=metrics.total_exposure,
                projected_position_weight=0.0,
                projected_positions_count=metrics.positions_count,
                reasons=["No buy-side change requested"],
            )
        price = float(decision.price or 0.0)
        if price <= 0:
            return WhatIfResult(
                approved=False,
                projected_cash=portfolio.cash,
                projected_total_exposure=portfolio_metrics(portfolio).total_exposure,
                projected_position_weight=0.0,
                projected_positions_count=portfolio_metrics(portfolio).positions_count,
                reasons=["Нет цены для оценки покупки"],
            )
        value = max(0.0, float(decision.quantity) * price)
        projected_cash = float(portfolio.cash) - value
        total_value = max(float(portfolio.total_value), 1.0)
        current_position = get_position(portfolio, decision.symbol)
        current_value = 0.0 if current_position is None else current_position.quantity * current_position.market_price
        projected_position_weight = (current_value + value) / total_value
        metrics = portfolio_metrics(portfolio)
        projected_exposure = (metrics.gross_position_value + value) / total_value
        projected_positions_count = metrics.positions_count + (1 if current_position is None and value > 0 else 0)
        reasons: list[str] = []
        if projected_cash < 0:
            reasons.append("Недостаточно cash для сделки")
        if projected_exposure > max_total_exposure:
            reasons.append("Сделка превышает максимальную общую экспозицию")
        if projected_position_weight > max_position_size:
            reasons.append("Сделка превышает лимит позиции")
        return WhatIfResult(
            approved=not reasons,
            projected_cash=round(projected_cash, 2),
            projected_total_exposure=round(projected_exposure, 4),
            projected_position_weight=round(projected_position_weight, 4),
            projected_positions_count=projected_positions_count,
            reasons=reasons,
        )
