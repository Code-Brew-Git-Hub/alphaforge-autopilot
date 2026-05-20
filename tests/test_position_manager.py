from __future__ import annotations

from alphaforge.core.schemas import PortfolioState, Position
from alphaforge.execution.position_manager import PositionManager


def test_resolve_market_price_prefers_snapshot():
    portfolio = PortfolioState(
        cash=100_000,
        total_value=100_000,
        positions=[Position(symbol="SBER", quantity=0, avg_price=0, market_price=0, pnl=0, weight=0)],
    )
    price = PositionManager.resolve_market_price("SBER", portfolio, {"SBER": 250.5})
    assert price == 250.5


def test_apply_market_prices_revalues_portfolio():
    portfolio = PortfolioState(
        cash=900_000,
        total_value=1_000_000,
        positions=[
            Position(symbol="SBER", quantity=100, avg_price=200, market_price=200, pnl=0, weight=0.02),
        ],
    )
    updated = PositionManager.apply_market_prices(portfolio, {"SBER": 250.0})
    assert updated.positions[0].market_price == 250.0
    assert updated.total_value == 900_000 + 100 * 250.0


def test_exposure_fraction():
    portfolio = PortfolioState(
        cash=500_000,
        total_value=1_000_000,
        positions=[
            Position(symbol="SBER", quantity=100, avg_price=100, market_price=5000, pnl=0, weight=0.5),
        ],
    )
    assert PositionManager.exposure_fraction(portfolio) == 0.5
