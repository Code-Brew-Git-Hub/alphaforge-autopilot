from __future__ import annotations

from alphaforge.core.schemas import Opportunity, PortfolioState, PortfolioAction, RiskMode, TradeAction
from alphaforge.portfolio.position_sizer import PositionSizer


class AdaptiveCapitalAllocator:
    def __init__(self, position_sizer: PositionSizer | None = None) -> None:
        self.position_sizer = position_sizer or PositionSizer()

    def build_action(self, portfolio: PortfolioState, opportunity: Opportunity, price: float, risk_mode: RiskMode) -> PortfolioAction:
        quantity = self.position_sizer.size_for(portfolio, opportunity, price, risk_mode)
        action = TradeAction.BUY if quantity > 0 and not opportunity.blocked else TradeAction.REJECT
        return PortfolioAction(
            symbol=opportunity.symbol,
            action=action,
            target_quantity=quantity,
            quantity_delta=quantity,
            estimated_price=price,
            estimated_value=round(quantity * price, 2),
            reason=f"alpha={opportunity.alpha_score}, capital_preservation={opportunity.capital_preservation_score}",
        )
