from __future__ import annotations

from typing import Any, Dict, List, Optional

from alphaforge.core.schemas import FeatureSet, Opportunity, StrategySignal
from alphaforge.strategies.base import BaseStrategy


class StrategyArena:
    """Run all strategies and collect competing signals."""

    def compete(
        self,
        strategies: List[BaseStrategy],
        opportunity: Opportunity,
        features: FeatureSet,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[StrategySignal]:
        signals: List[StrategySignal] = []
        for strategy in strategies:
            if not strategy.enabled:
                continue
            signals.append(strategy.evaluate(opportunity, features, context))
        return signals

    @staticmethod
    def scoreboard(signals: List[StrategySignal]) -> Dict[str, float]:
        board: Dict[str, float] = {}
        for signal in signals:
            board[signal.strategy_name] = round(
                board.get(signal.strategy_name, 0.0) + signal.confidence,
                3,
            )
        return board
