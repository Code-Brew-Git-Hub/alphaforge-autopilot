from __future__ import annotations

from alphaforge.core.schemas import PortfolioHeat, PortfolioState, RiskMode
from alphaforge.portfolio.state import portfolio_metrics


class PortfolioHeatMeter:
    """Compact portfolio overheating metric used by Risk Room and risk mode logic."""

    def calculate(self, portfolio: PortfolioState, daily_drawdown: float = 0.0, correlation_pressure: float = 0.0) -> PortfolioHeat:
        metrics = portfolio_metrics(portfolio)
        exposure_component = min(40.0, metrics.total_exposure * 45.0)
        concentration_component = min(25.0, metrics.largest_position_weight * 100.0)
        count_component = min(15.0, max(0, metrics.positions_count - 4) * 3.0)
        drawdown_component = min(20.0, abs(min(daily_drawdown, 0.0)) * 700.0)
        correlation_component = min(15.0, max(0.0, correlation_pressure) * 15.0)
        heat = min(100.0, exposure_component + concentration_component + count_component + drawdown_component + correlation_component)
        reasons: list[str] = []
        if metrics.total_exposure > 0.80:
            reasons.append("Высокая общая экспозиция")
        if metrics.largest_position_weight > 0.20:
            reasons.append("Крупная концентрация в одной позиции")
        if daily_drawdown < -0.02:
            reasons.append("Заметная дневная просадка")
        if correlation_pressure > 0.7:
            reasons.append("Высокая корреляционная нагрузка")
        mode = RiskMode.NORMAL
        if heat >= 85:
            mode = RiskMode.LOCKDOWN
        elif heat >= 65:
            mode = RiskMode.DEFENSE
        elif heat <= 35 and daily_drawdown >= -0.005:
            mode = RiskMode.OPPORTUNITY
        return PortfolioHeat(
            heat_score=round(heat, 2),
            mode=mode,
            components={
                "exposure": round(exposure_component, 2),
                "concentration": round(concentration_component, 2),
                "positions_count": round(count_component, 2),
                "drawdown": round(drawdown_component, 2),
                "correlation": round(correlation_component, 2),
            },
            reasons=reasons,
        )
