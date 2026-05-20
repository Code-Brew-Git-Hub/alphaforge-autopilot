from __future__ import annotations

from dataclasses import dataclass

from alphaforge.core.schemas import Opportunity


@dataclass
class ShadowIdea:
    cycle_id: str
    symbol: str
    virtual_entry_price: float
    alpha_score: float
    reason: str


class ShadowPortfolio:
    def __init__(self) -> None:
        self.ideas: list[ShadowIdea] = []

    def add_from_rejected_opportunity(self, cycle_id: str, opportunity: Opportunity, price: float, reason: str) -> ShadowIdea:
        idea = ShadowIdea(cycle_id=cycle_id, symbol=opportunity.symbol, virtual_entry_price=price, alpha_score=opportunity.alpha_score, reason=reason)
        self.ideas.append(idea)
        return idea

    def mark_to_market(self, latest_prices: dict[str, float]) -> list[dict[str, float | str]]:
        rows: list[dict[str, float | str]] = []
        for idea in self.ideas:
            current = latest_prices.get(idea.symbol)
            if not current:
                continue
            pnl_pct = (current - idea.virtual_entry_price) / idea.virtual_entry_price if idea.virtual_entry_price else 0.0
            rows.append({"symbol": idea.symbol, "entry": idea.virtual_entry_price, "current": current, "pnl_pct": round(pnl_pct, 4), "reason": idea.reason})
        return rows
