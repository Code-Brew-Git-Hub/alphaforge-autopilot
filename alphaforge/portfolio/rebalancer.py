from __future__ import annotations

from alphaforge.core.schemas import PortfolioAction, PortfolioState, TradeAction


class RebalancingEngine:
    def suggest_reductions(self, portfolio: PortfolioState, max_position_size: float) -> list[PortfolioAction]:
        actions: list[PortfolioAction] = []
        total_value = max(portfolio.total_value, 1.0)
        for position in portfolio.positions:
            value = position.quantity * position.market_price
            weight = value / total_value
            if weight > max_position_size and position.quantity > 0:
                excess_value = value - total_value * max_position_size
                quantity_delta = max(1, int(excess_value // max(position.market_price, 1.0)))
                actions.append(
                    PortfolioAction(
                        symbol=position.symbol,
                        action=TradeAction.REDUCE,
                        quantity_delta=-quantity_delta,
                        estimated_price=position.market_price,
                        estimated_value=round(quantity_delta * position.market_price, 2),
                        reason="Позиция превышает лимит веса в портфеле",
                    )
                )
        return actions
