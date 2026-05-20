from __future__ import annotations

from alphaforge.core.schemas import Opportunity


class MissedOpportunityAnalyzer:
    def analyze(self, opportunities: list[Opportunity], executed_symbol: str | None, latest_prices: dict[str, float], next_prices: dict[str, float]) -> list[dict[str, object]]:
        missed: list[dict[str, object]] = []
        for opportunity in opportunities:
            if opportunity.symbol == executed_symbol or opportunity.blocked:
                continue
            start = latest_prices.get(opportunity.symbol)
            end = next_prices.get(opportunity.symbol)
            if not start or not end:
                continue
            move = (end - start) / start
            if move > 0.01 and opportunity.alpha_score >= 65:
                missed.append({
                    "symbol": opportunity.symbol,
                    "alpha_score": opportunity.alpha_score,
                    "missed_return": round(move, 4),
                    "reason": "Качественная opportunity выросла без исполнения",
                })
        return missed
