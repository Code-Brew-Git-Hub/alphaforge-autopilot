from __future__ import annotations

from alphaforge.core.schemas import Opportunity, PortfolioAction, PortfolioState, TradeAction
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

    def suggest_rotation_actions(
        self,
        portfolio: PortfolioState,
        opportunities: list[Opportunity],
        latest_prices: dict[str, float],
        *,
        min_alpha: float = 70.0,
        min_score_gap: float = 12.0,
    ) -> list[PortfolioAction]:
        """Sell weakest held name to free capital for a stronger opportunity."""
        positions = position_map(portfolio)
        if not opportunities or not positions:
            return []
        best = opportunities[0]
        if best.blocked or best.action_candidate not in {TradeAction.BUY, TradeAction.ADD}:
            return []
        if best.symbol in positions:
            return []
        if best.alpha_score < min_alpha:
            return []
        held_in_top = [o for o in opportunities[1:6] if o.symbol in positions]
        if held_in_top and best.alpha_score - held_in_top[0].alpha_score < min_score_gap:
            return []
        weakest = min(positions.values(), key=lambda p: p.pnl)
        price = float(
            latest_prices.get(weakest.symbol) or weakest.market_price or weakest.avg_price or 0.0
        )
        if price <= 0:
            return []
        if weakest.pnl < 0:
            qty = weakest.quantity
            action = TradeAction.CLOSE
            reason = f"Ротация: закрыть убыточную {weakest.symbol} ради {best.symbol}"
        else:
            qty = max(1, int(weakest.quantity * 0.5))
            action = TradeAction.REDUCE
            reason = f"Ротация: частично {weakest.symbol} ради {best.symbol} (alpha={best.alpha_score:.0f})"
        return [
            PortfolioAction(
                symbol=weakest.symbol,
                action=action,
                quantity_delta=-qty,
                estimated_price=price,
                estimated_value=round(qty * price, 2),
                reason=reason,
            )
        ]
