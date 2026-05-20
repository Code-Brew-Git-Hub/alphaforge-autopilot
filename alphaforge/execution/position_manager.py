from __future__ import annotations

import logging
from typing import Mapping, Optional

from alphaforge.core.schemas import PortfolioState, Position

logger = logging.getLogger(__name__)


class PositionManager:
    """Reconciles remote broker portfolio with last persisted snapshot (best-effort)."""

    @staticmethod
    def resolve_market_price(
        symbol: str,
        portfolio: PortfolioState,
        latest_prices: Mapping[str, float],
    ) -> float:
        """Broker-agnostic price lookup: snapshot prices, then position marks."""
        price = float(latest_prices.get(symbol) or 0.0)
        if price > 0:
            return price
        for position in portfolio.positions:
            if position.symbol == symbol:
                if position.market_price > 0:
                    return position.market_price
                if position.avg_price > 0:
                    return position.avg_price
        return 0.0

    @staticmethod
    def apply_market_prices(
        portfolio: PortfolioState,
        latest_prices: Mapping[str, float],
    ) -> PortfolioState:
        if not latest_prices or not portfolio.positions:
            return portfolio
        positions: list[Position] = []
        total_positions = 0.0
        for pos in portfolio.positions:
            market = PositionManager.resolve_market_price(pos.symbol, portfolio, latest_prices)
            if market <= 0:
                market = pos.market_price or pos.avg_price
            value = pos.quantity * market
            total_positions += value
            positions.append(pos.model_copy(update={"market_price": round(market, 4)}))
        total_value = portfolio.cash + total_positions
        if total_value > 0:
            positions = [
                p.model_copy(
                    update={"weight": round((p.quantity * p.market_price) / total_value, 4)}
                )
                for p in positions
            ]
        return portfolio.model_copy(
            update={
                "positions": positions,
                "total_value": round(total_value, 2),
            }
        )

    @staticmethod
    def exposure_fraction(portfolio: PortfolioState) -> float:
        if portfolio.total_value <= 0:
            return 0.0
        invested = sum(p.quantity * p.market_price for p in portfolio.positions)
        return invested / portfolio.total_value

    @staticmethod
    def reconcile(
        remote: PortfolioState,
        local: Optional[PortfolioState],
        *,
        latest_prices: Optional[Mapping[str, float]] = None,
    ) -> PortfolioState:
        if not local or not local.positions:
            base = remote
        else:
            local_map = {p.symbol: p for p in local.positions}
            merged: list[Position] = []
            for rp in remote.positions:
                lp = local_map.get(rp.symbol)
                if lp and lp.quantity != rp.quantity:
                    logger.info(
                        "Position reconcile %s: local_qty=%s remote_qty=%s (using remote)",
                        rp.symbol,
                        lp.quantity,
                        rp.quantity,
                    )
                merged.append(rp)
            base = PortfolioState(
                cash=remote.cash,
                total_value=remote.total_value,
                positions=merged,
                updated_at=remote.updated_at,
            )
        if latest_prices:
            return PositionManager.apply_market_prices(base, latest_prices)
        return base
