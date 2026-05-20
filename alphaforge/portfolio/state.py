from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Optional

from alphaforge.core.schemas import PortfolioState, Position


@dataclass(frozen=True)
class PortfolioMetrics:
    cash_fraction: float
    total_exposure: float
    positions_count: int
    largest_position_weight: float
    gross_position_value: float


def position_map(portfolio: PortfolioState) -> Dict[str, Position]:
    return {position.symbol: position for position in portfolio.positions}


def get_position(portfolio: PortfolioState, symbol: str) -> Optional[Position]:
    return position_map(portfolio).get(symbol)


def position_market_value(position: Position) -> float:
    return max(0.0, float(position.quantity) * float(position.market_price))


def portfolio_metrics(portfolio: PortfolioState) -> PortfolioMetrics:
    total_value = max(float(portfolio.total_value), 1.0)
    values = [position_market_value(position) for position in portfolio.positions if position.quantity > 0]
    gross = sum(values)
    weights = [value / total_value for value in values]
    return PortfolioMetrics(
        cash_fraction=max(0.0, float(portfolio.cash) / total_value),
        total_exposure=min(1.0, gross / total_value),
        positions_count=len(values),
        largest_position_weight=max(weights, default=0.0),
        gross_position_value=gross,
    )


def estimate_new_position_weight(portfolio: PortfolioState, additional_value: float) -> float:
    total_value = max(float(portfolio.total_value), 1.0)
    return max(0.0, float(additional_value) / total_value)
