from __future__ import annotations

from typing import Dict, Set

from alphaforge.strategies.health import StrategyHealthScore


class StrategyQuarantine:
    """Disable strategies with persistently poor health."""

    def __init__(self, health: StrategyHealthScore, min_health: float = 0.25, min_samples: int = 5) -> None:
        self._health = health
        self._min_health = min_health
        self._min_samples = min_samples
        self._manual: Set[str] = set()

    def quarantine(self, strategy_name: str) -> None:
        self._manual.add(strategy_name)

    def is_quarantined(self, strategy_name: str) -> bool:
        if strategy_name in self._manual:
            return True
        if self._health.samples(strategy_name) < self._min_samples:
            return False
        return self._health.score(strategy_name) < self._min_health

    def status(self) -> Dict[str, bool]:
        names = set(self._manual)
        return {name: self.is_quarantined(name) for name in names}
