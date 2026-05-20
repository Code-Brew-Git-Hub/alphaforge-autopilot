from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from alphaforge.core.schemas import FeatureSet, Opportunity, StrategySignal, TradeAction


class BaseStrategy(ABC):
    name: str = "base"

    def __init__(self, config: Dict[str, Any] | None = None) -> None:
        self.config = config or {}
        self.enabled = bool(self.config.get("enabled", True))
        self.weight = float(self.config.get("weight", 1.0))

    @abstractmethod
    def evaluate(
        self,
        opportunity: Opportunity,
        features: FeatureSet,
        context: Optional[Dict[str, Any]] = None,
    ) -> StrategySignal:
        raise NotImplementedError

    def _hold(self, symbol: str, reason: str) -> StrategySignal:
        return StrategySignal(
            strategy_name=self.name,
            symbol=symbol,
            action=TradeAction.HOLD,
            confidence=0.35,
            reason=reason,
        )
