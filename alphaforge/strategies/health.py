from __future__ import annotations

from collections import defaultdict
from typing import Dict


class StrategyHealthScore:
    """Track recent strategy outcomes and compute health 0..1."""

    def __init__(self) -> None:
        self._wins: Dict[str, int] = defaultdict(int)
        self._total: Dict[str, int] = defaultdict(int)

    def record(self, strategy_name: str, positive: bool) -> None:
        self._total[strategy_name] += 1
        if positive:
            self._wins[strategy_name] += 1

    def samples(self, strategy_name: str) -> int:
        return self._total[strategy_name]

    def score(self, strategy_name: str) -> float:
        total = self._total[strategy_name]
        if total == 0:
            return 0.75
        return round(self._wins[strategy_name] / total, 3)
