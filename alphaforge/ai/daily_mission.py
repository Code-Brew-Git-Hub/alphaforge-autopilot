from __future__ import annotations

from alphaforge.core.schemas import RiskMode


class DailyMissionPlanner:
    def build(self, risk_mode: RiskMode, turnover_progress: float) -> dict[str, object]:
        forbidden: list[str] = []
        if risk_mode in {RiskMode.DEFENSE, RiskMode.LOCKDOWN}:
            forbidden.append("новые сделки со слабым Alpha Score")
        if turnover_progress < 0.5:
            focus = "Добрать оборот только через валидные сделки и ребалансировки"
        else:
            focus = "Сохранять качество входов и защищать портфель"
        return {"risk_mode": risk_mode, "focus": focus, "forbidden": forbidden}
