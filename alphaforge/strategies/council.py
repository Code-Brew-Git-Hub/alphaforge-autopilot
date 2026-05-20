from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Optional

from alphaforge.core.schemas import CouncilDecision, FeatureSet, Opportunity, StrategySignal, TradeAction
from alphaforge.strategies.arena import StrategyArena
from alphaforge.strategies.base import BaseStrategy
from alphaforge.strategies.confidence import ConfidenceCalibration
from alphaforge.strategies.quarantine import StrategyQuarantine


class StrategyCouncil:
    """Aggregate strategy votes into CouncilDecision with conflict level."""

    def __init__(
        self,
        strategies: List[BaseStrategy],
        quarantine: StrategyQuarantine,
        confidence_threshold: float = 0.60,
    ) -> None:
        self._strategies = strategies
        self._quarantine = quarantine
        self._arena = StrategyArena()
        self._calibration = ConfidenceCalibration()
        self._confidence_threshold = confidence_threshold

    def decide(
        self,
        opportunities: List[Opportunity],
        features_by_symbol: Dict[str, FeatureSet],
        top_n: int = 5,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[CouncilDecision]:
        active = [s for s in self._strategies if s.enabled and not self._quarantine.is_quarantined(s.name)]
        decisions: List[CouncilDecision] = []
        for opportunity in opportunities[:top_n]:
            if opportunity.blocked or opportunity.action_candidate == TradeAction.REJECT:
                decisions.append(self._rejected_decision(opportunity))
                continue
            features = features_by_symbol.get(opportunity.symbol)
            if features is None:
                decisions.append(self._rejected_decision(opportunity, reason="missing features"))
                continue
            raw_signals = self._arena.compete(active, opportunity, features, context)
            signals = [self._calibration.calibrate(sig, opportunity) for sig in raw_signals]
            decisions.append(self._merge(opportunity, signals))
        return decisions

    def _rejected_decision(self, opportunity: Opportunity, reason: str = "blocked opportunity") -> CouncilDecision:
        return CouncilDecision(
            symbol=opportunity.symbol,
            final_action=TradeAction.REJECT,
            confidence=0.0,
            conflict_level="LOW",
            signals=[],
            reason=f"{reason}; flags={','.join(opportunity.risk_flags[:3])}",
        )

    def _merge(self, opportunity: Opportunity, signals: List[StrategySignal]) -> CouncilDecision:
        if not signals:
            return CouncilDecision(
                symbol=opportunity.symbol,
                final_action=TradeAction.HOLD,
                confidence=0.0,
                conflict_level="HIGH",
                signals=[],
                reason="no strategy signals",
            )
        weighted: Counter[TradeAction] = Counter()
        for signal in signals:
            weighted[signal.action] += signal.confidence * self._strategy_weight(signal.strategy_name)
        final_action = weighted.most_common(1)[0][0]
        buy_sell = {s.action for s in signals if s.action in {TradeAction.BUY, TradeAction.SELL, TradeAction.REDUCE}}
        conflict = "LOW"
        if TradeAction.BUY in buy_sell and (TradeAction.SELL in buy_sell or TradeAction.REDUCE in buy_sell):
            conflict = "HIGH"
        elif len(buy_sell) > 1:
            conflict = "MEDIUM"
        confidence = min(0.98, sum(s.confidence for s in signals) / len(signals))
        if opportunity.blocked or confidence < self._confidence_threshold:
            final_action = TradeAction.HOLD
        if conflict == "HIGH" and final_action == TradeAction.BUY:
            final_action = TradeAction.HOLD
        reason = (
            f"alpha={opportunity.alpha_score:.1f}, preservation={opportunity.capital_preservation_score:.1f}, "
            f"votes={ {k.value: round(v, 3) for k, v in weighted.items()} }, "
            f"thesis_invalidation={opportunity.thesis.invalidation_conditions[:2] if opportunity.thesis else []}"
        )
        return CouncilDecision(
            symbol=opportunity.symbol,
            final_action=final_action,
            confidence=round(confidence, 3),
            conflict_level=conflict,
            signals=signals,
            reason=reason,
        )

    def _strategy_weight(self, strategy_name: str) -> float:
        for strategy in self._strategies:
            if strategy.name == strategy_name:
                return strategy.weight
        return 1.0
