from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone


class OvertradingGuard:
    def __init__(self, max_trades_per_day: int = 80, max_trades_per_hour: int = 20) -> None:
        self.max_trades_per_day = max_trades_per_day
        self.max_trades_per_hour = max_trades_per_hour
        self.trade_times: deque[datetime] = deque()

    def record_trade(self, timestamp: datetime | None = None) -> None:
        self.trade_times.append(timestamp or datetime.now(timezone.utc))
        self._cleanup()

    def can_trade(self, timestamp: datetime | None = None) -> tuple[bool, str]:
        now = timestamp or datetime.now(timezone.utc)
        self._cleanup(now)
        daily = len([t for t in self.trade_times if now - t <= timedelta(days=1)])
        hourly = len([t for t in self.trade_times if now - t <= timedelta(hours=1)])
        if daily >= self.max_trades_per_day:
            return False, "Превышен дневной лимит сделок"
        if hourly >= self.max_trades_per_hour:
            return False, "Превышен часовой лимит сделок"
        return True, "PASS"

    def _cleanup(self, now: datetime | None = None) -> None:
        now = now or datetime.now(timezone.utc)
        while self.trade_times and now - self.trade_times[0] > timedelta(days=1):
            self.trade_times.popleft()
