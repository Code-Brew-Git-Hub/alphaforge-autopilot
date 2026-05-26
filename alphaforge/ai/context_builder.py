from __future__ import annotations

from typing import Any

from alphaforge.core.schemas import (
    CouncilDecision,
    Opportunity,
    PortfolioState,
    RiskMode,
    TurnoverState,
)


def build_trading_context(
    *,
    portfolio: PortfolioState,
    opportunities: list[Opportunity],
    council_decisions: list[CouncilDecision],
    latest_prices: dict[str, float],
    allowed_symbols: list[str],
    risk_mode: RiskMode,
    daily_drawdown: float,
    portfolio_heat: float,
    turnover_state: TurnoverState,
    algorithm_hint: dict[str, Any] | None = None,
    algopack_by_symbol: dict[str, dict[str, Any]] | None = None,
    max_opportunities: int = 8,
) -> dict[str, Any]:
    """Compact payload for LLM trading decision (algorithms supply facts, LLM chooses action)."""
    positions = []
    for p in portfolio.positions:
        price = p.market_price or p.avg_price or latest_prices.get(p.symbol, 0.0)
        pnl_pct = round((price - p.avg_price) / p.avg_price * 100, 2) if p.avg_price > 0 else 0.0
        positions.append(
            {
                "symbol": p.symbol,
                "quantity": p.quantity,
                "avg_price": p.avg_price,
                "market_price": p.market_price,
                "market_value": round(p.quantity * price, 2),
                "pnl": p.pnl,
                "pnl_pct": pnl_pct,
                "weight": p.weight,
            }
        )
    opps = []
    for opp in opportunities[:max_opportunities]:
        opps.append(
            {
                "symbol": opp.symbol,
                "action_candidate": str(opp.action_candidate),
                "alpha_score": opp.alpha_score,
                "capital_preservation_score": opp.capital_preservation_score,
                "risk_reward": opp.risk_reward,
                "blocked": opp.blocked,
                "risk_flags": opp.risk_flags[:5],
                "reasons": opp.reasons[:5],
                "thesis": opp.thesis.hypothesis if opp.thesis else "",
            }
        )
    council = [
        {
            "symbol": d.symbol,
            "final_action": str(d.final_action),
            "confidence": d.confidence,
            "conflict_level": d.conflict_level,
            "reason": d.reason[:400],
        }
        for d in council_decisions[:max_opportunities]
    ]
    return {
        "portfolio": {
            "cash": portfolio.cash,
            "total_value": portfolio.total_value,
            "positions": positions,
        },
        "latest_prices": latest_prices,
        "allowed_symbols": allowed_symbols,
        "opportunities": opps,
        "strategy_council": council,
        "risk_context": {
            "risk_mode": str(risk_mode),
            "daily_drawdown_pct": round(daily_drawdown * 100, 2),
            "portfolio_heat": round(portfolio_heat, 1),
            "turnover_progress_pct": round(turnover_state.progress * 100, 1),
            "turnover_target_rub": turnover_state.target_rub,
            "turnover_current_rub": turnover_state.current_rub,
        },
        "algorithm_recommendation": algorithm_hint,
        "algopack_metrics": algopack_by_symbol or {},
    }
