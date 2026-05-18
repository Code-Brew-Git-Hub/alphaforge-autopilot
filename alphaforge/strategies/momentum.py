from __future__ import annotations

from alphaforge.core.schemas import FeatureSet, Opportunity, StrategySignal, TradeAction
from alphaforge.strategies.base import BaseStrategy


class MomentumStrategy(BaseStrategy):
    name = "momentum"

    def evaluate(
        self,
        opportunity: Opportunity,
        features: FeatureSet,
        context: dict | None = None,
    ) -> StrategySignal:
        if opportunity.blocked:
            return self._hold(features.symbol, "opportunity blocked")
        if features.momentum_score < 0.52 or features.trend_score < 0.52:
            return self._hold(features.symbol, "momentum/trend below threshold")
        confidence = min(0.95, 0.45 + features.momentum_score * 0.35 + opportunity.alpha_score / 200)
        return StrategySignal(
            strategy_name=self.name,
            symbol=features.symbol,
            action=TradeAction.BUY,
            confidence=round(confidence, 3),
            reason=f"momentum={features.momentum_score:.2f}, trend={features.trend_score:.2f}",
            stop_loss=round(features.last_price * 0.97, 2),
            take_profit=round(features.last_price * 1.05, 2),
        )
