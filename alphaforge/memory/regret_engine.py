from __future__ import annotations


class RegretMinimizationEngine:
    def calculate_trade_regret(self, actual_return: float, best_alternative_return: float) -> dict[str, float | str]:
        regret = max(0.0, best_alternative_return - actual_return)
        level = "LOW"
        if regret > 0.03:
            level = "HIGH"
        elif regret > 0.01:
            level = "MEDIUM"
        return {"regret": round(regret, 4), "level": level}
