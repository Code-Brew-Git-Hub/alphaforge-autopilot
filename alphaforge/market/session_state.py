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
        local = now.astimezone(self._tz).time()
        if local < time(10, 0):
            return SessionState(SessionPhase.PRE_OPEN, False, "before main session")
        if time(10, 0) <= local < time(18, 40):
            return SessionState(SessionPhase.MAIN, True, "main session")
        if time(18, 40) <= local < time(18, 50):
            return SessionState(SessionPhase.CLOSING, False, "closing auction")
        return SessionState(SessionPhase.AFTER_HOURS, False, "after hours")
