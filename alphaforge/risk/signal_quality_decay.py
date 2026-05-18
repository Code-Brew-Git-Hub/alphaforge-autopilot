from __future__ import annotations

from alphaforge.core.schemas import Opportunity


class SignalQualityDecay:
    def compare(self, original: Opportunity, current: Opportunity) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if current.alpha_score < original.alpha_score - 18:
            reasons.append("Alpha Score сильно ухудшился")
        if current.capital_preservation_score < original.capital_preservation_score - 20:
            reasons.append("Capital Preservation ухудшился")
        if current.blocked:
            reasons.append("Текущая opportunity стала заблокированной")
        return bool(reasons), reasons
