from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class DrawdownTracker:
    """Tracks daily and peak drawdown for risk / turnover hints."""

    def __init__(self) -> None:
        self.peak_value: float = 0.0
        self.day_start_value: float | None = None
        self.day_start_date: str | None = None
        self.last_value: float = 0.0

    def update(self, portfolio_value: float, as_of: datetime | None = None) -> tuple[float, float]:
        as_of = as_of or datetime.now(timezone.utc)
        today = as_of.date().isoformat()
        value = max(0.0, float(portfolio_value))

        if self.day_start_date != today or self.day_start_value is None:
            self.day_start_date = today
            self.day_start_value = value

        if value > self.peak_value:
            self.peak_value = value

        self.last_value = value
        daily = (value - self.day_start_value) / self.day_start_value if self.day_start_value > 0 else 0.0
        total = (value - self.peak_value) / self.peak_value if self.peak_value > 0 else 0.0
        return daily, total

    def to_dict(self) -> dict[str, Any]:
        return {
            "peak_value": self.peak_value,
            "day_start_value": self.day_start_value,
            "day_start_date": self.day_start_date,
            "last_value": self.last_value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "DrawdownTracker":
        tracker = cls()
        if not data:
            return tracker
        tracker.peak_value = float(data.get("peak_value") or 0.0)
        tracker.day_start_value = data.get("day_start_value")
        if tracker.day_start_value is not None:
            tracker.day_start_value = float(tracker.day_start_value)
        tracker.day_start_date = data.get("day_start_date")
        tracker.last_value = float(data.get("last_value") or 0.0)
        return tracker
