from __future__ import annotations

from alphaforge.memory.storage import Storage


class TradeReplay:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def latest_timeline(self, limit: int = 20) -> list[dict[str, object]]:
        decisions = self.storage.fetch_recent_payloads("decisions", limit=limit)
        return [
            {
                "cycle_id": item.get("cycle_id"),
                "action": item.get("action"),
                "symbol": item.get("symbol"),
                "reason": item.get("reason", ""),
            }
            for item in decisions
        ]
