"""Execution Engine — converts approved TradeDecision into OrderRequest and sends to BrokerAdapter.

Rules:
- Never makes trade decisions itself: only executes pre-approved TradeDecision.
- Handles broker errors with retry/backoff — never crashes the agent.
- Every attempt is logged to Decision Trace via callback.
- Supports partial fills and delegates tracking to OrderTracker.
"""
from __future__ import annotations

import logging
import time
from typing import Callable, Optional

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.errors import BrokerError
from alphaforge.core.schemas import (
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
    TradeAction,
    TradeDecision,
)

logger = logging.getLogger(__name__)


class ExecutionEngine:
    """Translates a TradeDecision into broker calls with retry/backoff safety."""

    def __init__(
        self,
        broker: BrokerAdapter,
        max_retries: int = 3,
        retry_backoff_seconds: float = 1.5,
        on_order_result: Optional[Callable[[OrderResult], None]] = None,
    ) -> None:
        self.broker = broker
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.on_order_result = on_order_result  # hook for Decision Trace / storage

    def execute(self, decision: TradeDecision) -> Optional[OrderResult]:
        """Execute a TradeDecision. Returns OrderResult or None if not applicable."""
        if decision.action not in {TradeAction.BUY, TradeAction.SELL, TradeAction.ADD,
                                    TradeAction.REDUCE, TradeAction.CLOSE}:
            logger.debug("Skipping execution for action=%s symbol=%s", decision.action, decision.symbol)
            return None

        if not decision.symbol or decision.quantity <= 0:
            logger.warning("Invalid decision: symbol=%s quantity=%s", decision.symbol, decision.quantity)
            return None

        side = OrderSide.BUY if decision.action in {TradeAction.BUY, TradeAction.ADD} else OrderSide.SELL
        order = OrderRequest(
            symbol=decision.symbol,
            side=side,
            quantity=decision.quantity,
            limit_price=decision.price if decision.price else None,
            reason=decision.reason,
        )

        result = self._place_with_retry(order)
        if self.on_order_result and result:
            try:
                self.on_order_result(result)
            except Exception as e:
                logger.warning("on_order_result callback failed: %s", e)
        return result

    def _place_with_retry(self, order: OrderRequest) -> Optional[OrderResult]:
        last_error: Optional[str] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                result = self.broker.place_order(order)
                logger.info(
                    "Order placed: symbol=%s side=%s qty=%d status=%s attempt=%d",
                    order.symbol, order.side, order.quantity, result.status, attempt,
                )
                if result.status == OrderStatus.REJECTED:
                    logger.warning("Order REJECTED: %s — no retry", result.message)
                    return result
                return result
            except BrokerError as exc:
                last_error = str(exc)
                logger.warning("BrokerError attempt %d/%d: %s", attempt, self.max_retries, exc)
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * attempt)
            except Exception as exc:
                last_error = str(exc)
                logger.error("Unexpected error in place_order attempt %d: %s", attempt, exc)
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * attempt)

        # All retries exhausted — return synthetic FAILED result so agent can continue
        logger.error("All %d retries exhausted for %s. Last error: %s", self.max_retries, order.symbol, last_error)
        return OrderResult(
            client_order_id=order.client_order_id,
            symbol=order.symbol,
            side=order.side,
            requested_quantity=order.quantity,
            status=OrderStatus.FAILED,
            message=f"exhausted retries: {last_error}",
        )
