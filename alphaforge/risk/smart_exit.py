from __future__ import annotations

from alphaforge.core.schemas import PortfolioAction, Position, TradeAction


class SmartExitEngine:
    def evaluate(self, position: Position, signal_decayed: bool = False, stop_loss_pct: float = -0.025) -> PortfolioAction | None:
        if position.avg_price <= 0 or position.quantity <= 0:
            return None
        pnl_pct = (position.market_price - position.avg_price) / position.avg_price
        if pnl_pct <= stop_loss_pct:
            return PortfolioAction(
                symbol=position.symbol,
                action=TradeAction.CLOSE,
                quantity_delta=-position.quantity,
                estimated_price=position.market_price,
                estimated_value=round(position.quantity * position.market_price, 2),
                reason="Smart Exit: stop-loss condition",
            )
        if signal_decayed:
            qty = max(1, int(position.quantity * 0.5))
            return PortfolioAction(
                symbol=position.symbol,
                action=TradeAction.REDUCE,
                quantity_delta=-qty,
                estimated_price=position.market_price,
                estimated_value=round(qty * position.market_price, 2),
                reason="Smart Exit: signal decay",
            )
        return None
