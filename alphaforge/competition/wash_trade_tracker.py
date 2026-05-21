from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from alphaforge.core.schemas import OrderResult, OrderSide, OrderStatus


class WashTradeTracker:
    """Lightweight fill history for turnover wash-trade heuristics."""

    def __init__(self, max_records: int = 200) -> None:
        self._max_records = max_records
        self._fills: list[tuple[str, OrderSide, datetime]] = []

    def to_dict(self) -> dict[str, Any]:
        return {
            "fills": [
                {
                    "symbol": symbol,
                    "side": side.value if hasattr(side, "value") else str(side),
                    "ts": ts.isoformat(),
                }
                for symbol, side, ts in self._fills
            ]
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None, *, max_records: int = 200) -> "WashTradeTracker":
        tracker = cls(max_records=max_records)
        if not data:
            return tracker
        for item in data.get("fills") or []:
            try:
                tracker._fills.append(
                    (
                        str(item["symbol"]),
                        OrderSide(str(item["side"])),
                        datetime.fromisoformat(str(item["ts"]).replace("Z", "+00:00")),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        if len(tracker._fills) > max_records:
            tracker._fills = tracker._fills[-max_records:]
        return tracker

    def record(self, order: OrderResult | None) -> None:
        if not order or order.status not in {OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED}:
            return
        if not order.symbol:
            return
        side = order.side or OrderSide.BUY
        self._fills.append((order.symbol, side, datetime.now(timezone.utc)))
        if len(self._fills) > self._max_records:
            self._fills = self._fills[-self._max_records :]

    def round_trip_stats(self) -> tuple[int, float]:
        """
        Returns (max_round_trips_per_symbol, avg_holding_minutes).

        Round-trip = buy then sell (or sell then buy) on the same symbol.
        """
        by_symbol: dict[str, list[tuple[OrderSide, datetime]]] = defaultdict(list)
        for symbol, side, ts in self._fills:
            by_symbol[symbol].append((side, ts))

        max_trips = 0
        holding_samples: list[float] = []
        for events in by_symbol.values():
            trips = 0
            i = 0
            while i < len(events) - 1:
                side_a, t_a = events[i]
                side_b, t_b = events[i + 1]
                if side_a != side_b:
                    trips += 1
                    holding_samples.append(max((t_b - t_a).total_seconds() / 60.0, 0.0))
                    i += 2
                else:
                    i += 1
            max_trips = max(max_trips, trips)

        avg_hold = sum(holding_samples) / len(holding_samples) if holding_samples else 999.0
        return max_trips, avg_hold
