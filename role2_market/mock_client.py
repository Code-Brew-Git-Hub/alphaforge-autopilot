from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

from role2_market.models import CandleBar


class MockMoexIssClient:
    """Deterministic offline MOEX client for tests and demos."""

    def __init__(self, seed: int = 42) -> None:
        self._rng = random.Random(seed)

    def fetch_candles(self, secid: str, limit: int = 60) -> list[CandleBar]:
        now = datetime.now(timezone.utc)
        price = 100 + (hash(secid) % 50)
        bars: list[CandleBar] = []
        for i in range(limit):
            drift = math.sin(i / 7) * 0.8 + self._rng.uniform(-0.4, 0.4)
            open_p = price
            close_p = max(1.0, price + drift)
            high_p = max(open_p, close_p) + self._rng.uniform(0, 0.6)
            low_p = min(open_p, close_p) - self._rng.uniform(0, 0.6)
            bars.append(
                CandleBar(
                    begin=now - timedelta(days=limit - i),
                    open=round(open_p, 4),
                    high=round(high_p, 4),
                    low=round(low_p, 4),
                    close=round(close_p, 4),
                    volume=1_000_000 + self._rng.randint(0, 500_000),
                )
            )
            price = close_p
        return bars

    def fetch_last_prices(self, secids: list[str]) -> dict[str, float]:
        return {s: float(100 + (hash(s) % 50)) for s in secids}
