from __future__ import annotations

from alphaforge.core.schemas import MarketRegime, MarketRegimeName, TradeAction


class RegimePlaybooks:
    """Map market regime to allowed trade posture."""

    @staticmethod
    def allowed_action(regime: MarketRegime) -> TradeAction:
        if regime.name in {MarketRegimeName.NO_TRADE, MarketRegimeName.LOW_LIQUIDITY}:
            return TradeAction.REJECT
        if regime.name == MarketRegimeName.HIGH_VOLATILITY:
            return TradeAction.HOLD
        if regime.name == MarketRegimeName.TREND_DOWN:
            return TradeAction.HOLD
        return TradeAction.BUY
