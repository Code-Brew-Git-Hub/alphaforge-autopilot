from __future__ import annotations

from alphaforge.core.schemas import RiskMode


class ProfitProtectionMode:
    def mode_for_daily_pnl(self, daily_pnl_pct: float) -> RiskMode:
        if daily_pnl_pct >= 0.025:
            return RiskMode.DEFENSE
        if daily_pnl_pct >= 0.015:
            return RiskMode.NORMAL
        return RiskMode.NORMAL
