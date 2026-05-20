from __future__ import annotations

from alphaforge.core.schemas import FeatureSet, MarketRegimeName, Opportunity, StrategySignal, TradeAction
from alphaforge.strategies.base import BaseStrategy


class BreakoutStrategy(BaseStrategy):
    name = "breakout"

    def evaluate(
        self,
        opportunity: Opportunity,
        features: FeatureSet,
        context: dict | None = None,
    ) -> StrategySignal:
        if opportunity.blocked:
            return self._hold(features.symbol, "opportunity blocked")
        if features.regime != MarketRegimeName.BREAKOUT and features.volume_ratio < 1.25:
            return self._hold(features.symbol, "no breakout confirmation")
        confidence = min(0.9, 0.4 + min(features.volume_ratio, 2.0) * 0.15)
        return StrategySignal(
            strategy_name=self.name,
            symbol=features.symbol,
            action=TradeAction.BUY if opportunity.alpha_score >= 65 else TradeAction.HOLD,
            confidence=round(confidence, 3),
            reason=f"volume_ratio={features.volume_ratio:.2f}, regime={features.regime}",
            stop_loss=round(features.last_price * 0.965, 2),
            take_profit=round(features.last_price * 1.06, 2),
        )
