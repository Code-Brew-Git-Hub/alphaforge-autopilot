from __future__ import annotations

from alphaforge.core.schemas import PortfolioState, ScoringState


class ScoringTracker:
    def estimate(self, portfolio: PortfolioState, best_known_value: float | None = None, mode: str = "NORMAL") -> ScoringState:
        if best_known_value and best_known_value > 0:
            score = min(70.0, 70.0 / best_known_value * portfolio.total_value)
        else:
            score = 0.0
        return ScoringState(portfolio_value=portfolio.total_value, estimated_portfolio_score=round(score, 2), mode=mode)
