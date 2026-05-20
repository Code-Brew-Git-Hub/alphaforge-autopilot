from __future__ import annotations

from datetime import datetime, timezone

from alphaforge.core.schemas import AgentStatus


def touch_heartbeat(status: AgentStatus, *, error: str | None = None) -> AgentStatus:
    now = datetime.now(timezone.utc)
    update = {"last_heartbeat": now}
    if error is not None:
        update["last_error"] = error
    return status.model_copy(update=update)
