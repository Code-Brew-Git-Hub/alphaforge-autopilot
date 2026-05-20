from __future__ import annotations

from typing import List

from alphaforge.core.schemas import Opportunity, TradeAction


class OpportunityRanking:
    """Rank opportunities by alpha score with tie-breakers."""

    def rank(self, opportunities: List[Opportunity], top_n: int = 10) -> List[Opportunity]:
        ranked = sorted(
            opportunities,
            key=lambda o: (o.alpha_score, o.capital_preservation_score, o.risk_reward),
            reverse=True,
        )
        return ranked[:top_n]

    @staticmethod
    def best_actionable(opportunities: List[Opportunity]) -> Opportunity | None:
        for opp in opportunities:
            if not opp.blocked and opp.action_candidate == TradeAction.BUY:
                return opp
        return None
