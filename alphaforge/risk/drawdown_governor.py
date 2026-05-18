from __future__ import annotations

from alphaforge.core.schemas import RiskMode


class DrawdownGovernor:
    def mode_for(self, daily_drawdown: float, total_drawdown: float = 0.0) -> RiskMode:
        worst = min(daily_drawdown, total_drawdown)
        if worst <= -0.08 or daily_drawdown <= -0.035:
            return RiskMode.LOCKDOWN
        if worst <= -0.05 or daily_drawdown <= -0.02:
            return RiskMode.DEFENSE
        if daily_drawdown >= -0.005 and total_drawdown >= -0.02:
            return RiskMode.OPPORTUNITY
        return RiskMode.NORMAL
