from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmergencyState:
    emergency: bool
    reasons: list[str]


class EmergencyCaptain:
    def evaluate(
        self,
        broker_ok: bool = True,
        data_fresh: bool = True,
        llm_ok: bool = True,
        failed_orders_count: int = 0,
        volatility_shock: bool = False,
    ) -> EmergencyState:
        reasons: list[str] = []
        if not broker_ok:
            reasons.append("Broker/API недоступен")
        if not data_fresh:
            reasons.append("Данные устарели")
        if failed_orders_count >= 3:
            reasons.append("Слишком много неудачных заявок")
        if volatility_shock:
            reasons.append("Аномальная волатильность")
        # LLM failure alone is not emergency, only fallback information.
        return EmergencyState(emergency=bool(reasons), reasons=reasons)
