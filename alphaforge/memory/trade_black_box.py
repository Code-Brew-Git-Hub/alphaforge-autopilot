from __future__ import annotations

from typing import Any

from alphaforge.memory.storage import Storage


class TradeBlackBox:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.path = storage.black_box_dir / "black_box.jsonl"

    def record(self, event_type: str, payload: Any) -> None:
        self.storage.append_jsonl(self.path, {"event_type": event_type, "payload": payload})
