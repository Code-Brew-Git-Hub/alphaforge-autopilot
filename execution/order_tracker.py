"""Order Tracker — tracks live orders and handles partial fills.

Responsibilities:
- Keeps an in-memory registry of open/pending orders.
- Polls broker for status updates on pending orders.
- Detects partial fills and emits events.
- Persists order history to storage so it survives restart via RecoveryManager.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.errors import BrokerError
from alphaforge.core.schemas import OrderResult, OrderStatus

logger = logging.getLogger(__name__)

# Statuses that mean the order is no longer active
_TERMINAL_STATUSES = {OrderStatus.FILLED, OrderStatus.REJECTED, OrderStatus.CANCELED, OrderStatus.FAILED}


class OrderTracker:
    """Tracks open orders; polls for updates; handles partial fills."""

    def __init__(self, broker: BrokerAdapter) -> None:
        self.broker = broker
        # broker_order_id -> OrderResult
        self._orders: Dict[str, OrderResult] = {}

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, result: OrderResult) -> None:
        """Register a newly placed order for tracking."""
        key = result.broker_order_id or result.client_order_id
        self._orders[key] = result
        logger.debug("Registered order %s status=%s", key, result.status)

    # ------------------------------------------------------------------
    # Polling
    # ------------------------------------------------------------------

    def poll_pending(self) -> List[OrderResult]:
        """Poll the broker for status updates on all non-terminal orders.

        Returns list of orders whose status changed.
        """
        changed: List[OrderResult] = []
        keys = list(self._orders.keys())
        for key in keys:
            current = self._orders[key]
            if current.status in _TERMINAL_STATUSES:
                continue
            try:
                updated = self.broker.get_order_status(key)
            except BrokerError as exc:
                logger.warning("Could not poll order %s: %s", key, exc)
                continue
            except Exception as exc:
                logger.error("Unexpected error polling order %s: %s", key, exc)
                continue

            if updated.status != current.status:
                logger.info(
                    "Order %s status changed: %s → %s (filled=%s/%s)",
                    key,
                    current.status,
                    updated.status,
                    updated.filled_quantity,
                    updated.requested_quantity,
                )
                self._orders[key] = updated
                changed.append(updated)

                if self._is_partial(updated):
                    self._handle_partial_fill(updated)

        return changed

    def _is_partial(self, result: OrderResult) -> bool:
        return (
            result.status == OrderStatus.PARTIALLY_FILLED
            or (
                result.status == OrderStatus.FILLED
                and result.filled_quantity < result.requested_quantity
            )
        )

    def _handle_partial_fill(self, result: OrderResult) -> None:
        logger.warning(
            "Partial fill detected for %s: filled=%d requested=%d",
            result.symbol,
            result.filled_quantity,
            result.requested_quantity,
        )
        # Role teams can subscribe to this event via EventBus in future iterations.

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get(self, broker_order_id: str) -> Optional[OrderResult]:
        return self._orders.get(broker_order_id)

    def open_orders(self) -> List[OrderResult]:
        return [r for r in self._orders.values() if r.status not in _TERMINAL_STATUSES]

    def all_orders(self) -> List[OrderResult]:
        return list(self._orders.values())

    def cancel_stale(self, max_age_seconds: float = 120.0) -> List[OrderResult]:
        """Cancel orders that have been pending too long."""
        now = datetime.now(timezone.utc)
        canceled: List[OrderResult] = []
        for key, result in list(self._orders.items()):
            if result.status in _TERMINAL_STATUSES:
                continue
            age = (now - result.timestamp).total_seconds()
            if age > max_age_seconds:
                try:
                    canceled_result = self.broker.cancel_order(key)
                    self._orders[key] = canceled_result
                    canceled.append(canceled_result)
                    logger.info("Canceled stale order %s (age=%.0fs)", key, age)
                except BrokerError as exc:
                    logger.warning("Failed to cancel stale order %s: %s", key, exc)
        return canceled

    def load_from_list(self, orders: List[OrderResult]) -> None:
        """Restore tracker state from persisted order list (used by RecoveryManager)."""
        for result in orders:
            key = result.broker_order_id or result.client_order_id
            self._orders[key] = result
        logger.info("OrderTracker restored %d orders", len(orders))
