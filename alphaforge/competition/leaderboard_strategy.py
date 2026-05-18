from __future__ import annotations

from alphaforge.core.schemas import RiskMode, ScoringState, TurnoverState


class LeaderboardStrategy:
    def choose_competition_mode(self, scoring: ScoringState, turnover: TurnoverState, drawdown: float = 0.0) -> tuple[RiskMode, str]:
        if drawdown <= -0.03:
            return RiskMode.DEFENSE, "Protect portfolio after drawdown"
        if turnover.progress < 0.5:
            return RiskMode.OPPORTUNITY, "Need valid turnover progress while respecting risk"
        if scoring.mode == "PROTECT_LEAD":
            return RiskMode.DEFENSE, "Protect current standing"
        return RiskMode.NORMAL, "Balanced competition mode"
