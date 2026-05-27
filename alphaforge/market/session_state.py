from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timezone
from enum import Enum
from zoneinfo import ZoneInfo


class SessionPhase(str, Enum):
    PRE_OPEN = "PRE_OPEN"
    MAIN = "MAIN"
    CLOSING = "CLOSING"
    AFTER_HOURS = "AFTER_HOURS"


@dataclass(frozen=True)
class SessionState:
    phase: SessionPhase
    allow_new_entries: bool
    reason: str


class TradingSessionStateMachine:
    """MOEX equity session phases (MSK) — deterministic, no external deps."""

    def __init__(self, tz_name: str = "Europe/Moscow") -> None:
        self._tz = ZoneInfo(tz_name)

    def evaluate(self, now: datetime | None = None) -> SessionState:
        now = now or datetime.now(timezone.utc)
        local_dt = now.astimezone(self._tz)
        local_time = local_dt.time()
        is_weekend = local_dt.weekday() >= 5  # 5=Saturday, 6=Sunday

        if is_weekend:
            if local_time < time(10, 0):
                return SessionState(SessionPhase.PRE_OPEN, False, "before weekend session")
            if time(10, 0) <= local_time <= time(19, 0):
                return SessionState(SessionPhase.MAIN, True, "weekend session")
            return SessionState(SessionPhase.AFTER_HOURS, False, "after weekend session")

        # Weekdays: 07:00-18:55 and 19:00-23:50 MSK.
        if local_time < time(7, 0):
            return SessionState(SessionPhase.PRE_OPEN, False, "before weekday session")
        if time(7, 0) <= local_time <= time(18, 55):
            return SessionState(SessionPhase.MAIN, True, "weekday main session")
        if time(18, 55) < local_time < time(19, 0):
            return SessionState(SessionPhase.CLOSING, False, "weekday session break")
        if time(19, 0) <= local_time <= time(23, 50):
            return SessionState(SessionPhase.MAIN, True, "weekday evening session")
        return SessionState(SessionPhase.AFTER_HOURS, False, "after hours")
