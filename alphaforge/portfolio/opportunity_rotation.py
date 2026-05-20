from __future__ import annotations

from alphaforge.core.schemas import Opportunity, PortfolioState
from alphaforge.portfolio.state import position_map


class OpportunityRotation:
    def rotation_notes(self, portfolio: PortfolioState, opportunities: list[Opportunity], min_score_gap: float = 12.0) -> list[str]:
        notes: list[str] = []
        positions = position_map(portfolio)
        if not opportunities:
            return ["Нет новых возможностей для ротации"]
        best = opportunities[0]
        held_symbols = set(positions)
        if best.symbol not in held_symbols:
            weakest = min(positions.values(), key=lambda p: p.pnl, default=None)
            if weakest and best.alpha_score >= 70:
                notes.append(f"Кандидат на ротацию: усилить {best.symbol}, слабая позиция {weakest.symbol}")
            else:
                notes.append(f"Новая лучшая возможность: {best.symbol}")
        else:
            notes.append(f"Лучшая возможность уже есть в портфеле: {best.symbol}")
        for opportunity in opportunities[1:5]:
            if best.alpha_score - opportunity.alpha_score >= min_score_gap:
                notes.append(f"{opportunity.symbol} заметно слабее лидера по Alpha Score")
        return notes
