from __future__ import annotations

from alphaforge.core.schemas import Position, PortfolioAction, TradeAction


class ProfitLockEngine:
    def evaluate_position(self, position: Position, take_partial_profit_pct: float = 0.04) -> PortfolioAction | None:
        if position.avg_price <= 0 or position.quantity <= 0:
            return None
        pnl_pct = (position.market_price - position.avg_price) / position.avg_price
        if pnl_pct >= take_partial_profit_pct:
            qty = max(1, int(position.quantity * 0.35))
            return PortfolioAction(
                symbol=position.symbol,
                action=TradeAction.TAKE_PROFIT,
                quantity_delta=-qty,
                estimated_price=position.market_price,
                estimated_value=round(qty * position.market_price, 2),
                reason="Profit Lock: частичная фиксация после сильного движения",
            )
        return None
