from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from alphaforge.core.schemas import OrderRequest, OrderResult
from alphaforge.memory.storage import Storage

logger = logging.getLogger(__name__)


class OrderTracker:
    """Persists order lifecycle events into /data (SQLite) for audit and recovery hints."""

    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self._recent: List[OrderResult] = []

    def record_event(self, event: str, order: OrderRequest, result: Optional[OrderResult], cycle_id: str) -> None:
        payload: Dict[str, Any] = {"event": event, "request": order.model_dump(mode="json")}
        if result is not None:
            payload["result"] = result.model_dump(mode="json")
        self.storage.insert(
            "orders",
            payload,
            cycle_id=cycle_id,
            symbol=order.symbol,
            status=result.status if result else event,
        )
        if result is not None:
            self._recent.append(result)
            self._recent = self._recent[-200:]

    def last_results(self, limit: int = 20) -> List[OrderResult]:
        return list(self._recent[-limit:])
