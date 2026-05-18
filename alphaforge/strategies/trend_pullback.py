from __future__ import annotations

from alphaforge.core.schemas import FeatureSet, MarketRegimeName, Opportunity, StrategySignal, TradeAction
from alphaforge.strategies.base import BaseStrategy


class TrendPullbackStrategy(BaseStrategy):
    name = "trend_pullback"

    def evaluate(
        self,
        opportunity: Opportunity,
        features: FeatureSet,
        context: dict | None = None,
    ) -> StrategySignal:
        if opportunity.blocked:
            return self._hold(features.symbol, "opportunity blocked")
        if features.regime != MarketRegimeName.TREND_UP:
            return self._hold(features.symbol, "not in trend up regime")
        if features.return_1 > 0 or features.momentum_score < 0.5:
            return self._hold(features.symbol, "waiting for pullback")
        confidence = min(0.85, 0.5 + features.trend_score * 0.25)
        return StrategySignal(
            strategy_name=self.name,
            symbol=features.symbol,
            action=TradeAction.BUY,
            confidence=round(confidence, 3),
            reason=f"pullback in uptrend ret1={features.return_1:.3f}",
            stop_loss=round(features.last_price * 0.975, 2),
            take_profit=round(features.last_price * 1.04, 2),
        )
