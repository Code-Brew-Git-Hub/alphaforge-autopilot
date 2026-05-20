from __future__ import annotations

from alphaforge.core.schemas import Opportunity, PortfolioState, RiskMode


class PositionSizer:
    def __init__(self, base_position_fraction: float = 0.10, cash_buffer_fraction: float = 0.15) -> None:
        self.base_position_fraction = base_position_fraction
        self.cash_buffer_fraction = cash_buffer_fraction

    def size_for(self, portfolio: PortfolioState, opportunity: Opportunity, price: float, risk_mode: RiskMode = RiskMode.NORMAL) -> int:
        if price <= 0 or portfolio.total_value <= 0:
            return 0
        mode_multiplier = {
            RiskMode.LOCKDOWN: 0.0,
            RiskMode.DEFENSE: 0.45,
            RiskMode.NORMAL: 1.0,
            RiskMode.OPPORTUNITY: 1.25,
        }[risk_mode]
        quality_multiplier = max(0.25, min(1.35, opportunity.alpha_score / 75.0))
        safety_multiplier = max(0.25, min(1.15, opportunity.capital_preservation_score / 75.0))
        target_value = portfolio.total_value * self.base_position_fraction * mode_multiplier * quality_multiplier * safety_multiplier
        max_spend = max(0.0, portfolio.cash - portfolio.total_value * self.cash_buffer_fraction)
        spend = min(target_value, max_spend)
        return max(0, int(spend // price))
