from __future__ import annotations

from typing import Any, Dict, Optional

from alphaforge.core.schemas import FeatureSet, MarketRegimeName, Opportunity, StrategySignal, TradeAction
from alphaforge.strategies.base import BaseStrategy


class DefensiveExitStrategy(BaseStrategy):
    name = "defensive_exit"

    def evaluate(
        self,
        opportunity: Opportunity,
        features: FeatureSet,
        context: Optional[Dict[str, Any]] = None,
    ) -> StrategySignal:
        context = context or {}
        positions = context.get("positions", {})
        held = features.symbol in positions and positions[features.symbol].quantity > 0

        if features.regime in {MarketRegimeName.HIGH_VOLATILITY, MarketRegimeName.TREND_DOWN}:
            action = TradeAction.REDUCE if held else TradeAction.HOLD
            return StrategySignal(
                strategy_name=self.name,
                symbol=features.symbol,
                action=action,
                confidence=0.75,
                reason=f"defensive posture on {features.regime}, held={held}",
            )
        if opportunity.blocked:
            return StrategySignal(
                strategy_name=self.name,
                symbol=features.symbol,
                action=TradeAction.HOLD,
                confidence=0.6,
                reason="blocked opportunity — avoid new risk",
            )
        if held and features.return_5 < -0.02:
            return StrategySignal(
                strategy_name=self.name,
                symbol=features.symbol,
                action=TradeAction.REDUCE,
                confidence=0.7,
                reason="protect open position after adverse move",
            )
        return self._hold(features.symbol, "no defensive action required")
