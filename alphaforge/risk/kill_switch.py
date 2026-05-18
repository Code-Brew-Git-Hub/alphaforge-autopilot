from __future__ import annotations


class KillSwitchPolicy:
    def should_stop_new_trades(self, daily_drawdown: float, failed_orders_count: int = 0, rule_violations: int = 0) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if daily_drawdown <= -0.035:
            reasons.append("Дневная просадка достигла kill-switch лимита")
        if failed_orders_count >= 5:
            reasons.append("Слишком много ошибок исполнения")
        if rule_violations > 0:
            reasons.append("Есть нарушения правил соревнования")
        return bool(reasons), reasons
