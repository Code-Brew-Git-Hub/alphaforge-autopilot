from __future__ import annotations

from typing import Mapping

from alphaforge.core.schemas import MemoryUpdate


class AdaptiveTradingMemory:
    def __init__(self, min_weight: float = 0.25, max_weight: float = 2.0, step: float = 0.08) -> None:
        self.min_weight = min_weight
        self.max_weight = max_weight
        self.step = step

    def update_strategy_weight(self, cycle_id: str, strategy_name: str, old_weight: float, pnl_pct: float, reason: str | None = None) -> MemoryUpdate:
        direction = 1 if pnl_pct > 0 else -1
        magnitude = min(2.0, abs(pnl_pct) / 0.01) * self.step
        new_weight = max(self.min_weight, min(self.max_weight, old_weight + direction * magnitude))
        return MemoryUpdate(
            cycle_id=cycle_id,
            change_type="strategy_weight",
            target=strategy_name,
            old_value=round(old_weight, 4),
            new_value=round(new_weight, 4),
            reason=reason or f"Post-trade pnl_pct={pnl_pct:.4f}",
            rollbackable=True,
        )

    def update_threshold(self, cycle_id: str, target: str, old_value: float, too_many_false_entries: bool) -> MemoryUpdate:
        new_value = old_value + 0.03 if too_many_false_entries else max(0.0, old_value - 0.01)
        return MemoryUpdate(
            cycle_id=cycle_id,
            change_type="threshold",
            target=target,
            old_value=round(old_value, 4),
            new_value=round(new_value, 4),
            reason="Корректировка порога по паттерну ошибок",
            rollbackable=True,
        )
