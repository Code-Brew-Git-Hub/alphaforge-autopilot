from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

import httpx

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.errors import BrokerError
from alphaforge.core.schemas import OrderRequest, OrderResult, OrderStatus
from alphaforge.execution.order_quality import analyze_order_quality
from alphaforge.execution.order_tracker import OrderTracker
from alphaforge.execution.partial_fills import normalize_fill

logger = logging.getLogger(__name__)


@dataclass
class ExecutionEngineConfig:
    submit_retries: int = 3
    retry_sleep_seconds: float = 1.0
    safe_mode_threshold: int = 5
    safe_mode_cooldown_cycles: int = 3


class ExecutionEngine:
    """OrderRequest → broker with retries, telemetry, and safe-mode gating."""

    def __init__(
        self,
        broker: BrokerAdapter,
        tracker: OrderTracker,
        config: Optional[ExecutionEngineConfig] = None,
    ) -> None:
        self.broker = broker
        self.tracker = tracker
        self.config = config or ExecutionEngineConfig()
        self.consecutive_failures = 0
        self.safe_mode_remaining_cycles = 0

    def _enter_safe_mode(self, reason: str) -> None:
        self.safe_mode_remaining_cycles = max(self.safe_mode_remaining_cycles, self.config.safe_mode_cooldown_cycles)
        logger.error("Entering execution safe mode (%s), cooldown_cycles=%s", reason, self.safe_mode_remaining_cycles)

    def on_cycle_start(self) -> None:
        if self.safe_mode_remaining_cycles > 0:
            self.safe_mode_remaining_cycles -= 1

    def submit(self, order: OrderRequest, cycle_id: str) -> OrderResult:
        self.tracker.record_event("submit_attempt", order, None, cycle_id=cycle_id)
        if self.safe_mode_remaining_cycles > 0:
            result = OrderResult(
                client_order_id=order.client_order_id,
                symbol=order.symbol,
                side=order.side,
                requested_quantity=order.quantity,
                status=OrderStatus.REJECTED,
                message="execution_safe_mode",
            )
            self.tracker.record_event("safe_mode_block", order, result, cycle_id=cycle_id)
            return result
        last_error: Optional[BaseException] = None
        for attempt in range(1, self.config.submit_retries + 1):
            try:
                raw = self.broker.place_order(order)
                result = normalize_fill(raw)
                self.tracker.record_event("submit_result", order, result, cycle_id=cycle_id)
                q = analyze_order_quality(result)
                logger.info(
                    "Order quality score=%.2f notes=%s status=%s",
                    q.score,
                    q.notes,
                    result.status,
                )
                if result.status == OrderStatus.FAILED:
                    self.consecutive_failures += 1
                else:
                    self.consecutive_failures = 0
                if self.consecutive_failures >= self.config.safe_mode_threshold:
                    self._enter_safe_mode("consecutive_failed_submissions")
                return result
            except (BrokerError, OSError, RuntimeError, httpx.HTTPError) as exc:
                last_error = exc
                self.consecutive_failures += 1
                logger.warning(
                    "Broker submit retry attempt=%s/%s err=%s",
                    attempt,
                    self.config.submit_retries,
                    exc,
                )
                time.sleep(self.config.retry_sleep_seconds * attempt)
        if self.consecutive_failures >= self.config.safe_mode_threshold:
            self._enter_safe_mode("post_retry_broker_errors")
        result = OrderResult(
            client_order_id=order.client_order_id,
            symbol=order.symbol,
            side=order.side,
            requested_quantity=order.quantity,
            status=OrderStatus.FAILED,
            message=f"broker_submit_failed: {last_error}",
        )
        self.tracker.record_event("submit_exhausted", order, result, cycle_id=cycle_id)
        return result
