from __future__ import annotations

from alphaforge.core.schemas import PortfolioHeat, RiskMode, TurnoverState


class AdaptiveRiskBudget:
    def choose_mode(self, heat: PortfolioHeat, daily_drawdown: float = 0.0, turnover_state: TurnoverState | None = None) -> RiskMode:
        if heat.mode == RiskMode.LOCKDOWN or daily_drawdown <= -0.03:
            return RiskMode.LOCKDOWN
        if heat.mode == RiskMode.DEFENSE or daily_drawdown <= -0.015:
            return RiskMode.DEFENSE
        if turnover_state and turnover_state.progress < 0.5 and heat.heat_score < 55 and daily_drawdown > -0.01:
            return RiskMode.OPPORTUNITY
        return heat.mode
