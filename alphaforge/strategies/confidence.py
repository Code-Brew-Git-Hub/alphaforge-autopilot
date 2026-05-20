from __future__ import annotations

from alphaforge.core.schemas import Opportunity, StrategySignal


class ConfidenceCalibration:
    """Calibrate strategy confidence using opportunity quality."""

    def calibrate(self, signal: StrategySignal, opportunity: Opportunity) -> StrategySignal:
        if signal.action.value in {"HOLD", "REJECT"}:
            return signal
        blended = (signal.confidence * 0.6) + (opportunity.alpha_score / 100 * 0.4)
        if opportunity.blocked:
            blended *= 0.5
        return signal.model_copy(update={"confidence": round(min(0.98, max(0.0, blended)), 3)})
