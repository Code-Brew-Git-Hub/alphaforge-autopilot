from __future__ import annotations

from alphaforge.core.schemas import FeatureSet, MarketRegimeName, Opportunity, StrategySignal, TradeAction
from alphaforge.strategies.base import BaseStrategy


class MeanReversionStrategy(BaseStrategy):
    name = "mean_reversion"

    def evaluate(
        self,
        opportunity: Opportunity,
        features: FeatureSet,
        context: dict | None = None,
    ) -> StrategySignal:
        if opportunity.blocked:
            return self._hold(features.symbol, "opportunity blocked")
        if features.regime not in {MarketRegimeName.RANGE, MarketRegimeName.TREND_DOWN}:
            return self._hold(features.symbol, "regime not suitable for mean reversion")
        if features.return_5 > -0.01:
            return self._hold(features.symbol, "no meaningful dip")
        confidence = min(0.8, 0.45 + abs(features.return_5) * 8)
        return StrategySignal(
            strategy_name=self.name,
            symbol=features.symbol,
            action=TradeAction.BUY,
            confidence=round(confidence, 3),
            reason=f"mean reversion dip ret5={features.return_5:.3f}",
            stop_loss=round(features.last_price * 0.97, 2),
            take_profit=round(features.last_price * 1.03, 2),
        )
