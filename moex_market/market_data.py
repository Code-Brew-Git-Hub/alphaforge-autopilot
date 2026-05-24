from __future__ import annotations

from typing import Protocol, runtime_checkable

from moex_market.models import AlgopackMetrics, CandleBar


@runtime_checkable
class MarketDataClient(Protocol):
    """Minimal market data surface for MOEX market data analyzers."""

    def fetch_candles(self, secid: str, limit: int | None = None) -> list[CandleBar]: ...

    def fetch_last_prices(self, secids: list[str]) -> dict[str, float]: ...


@runtime_checkable
class AlgopackCapableClient(MarketDataClient, Protocol):
    def fetch_algopack_metrics(self, secid: str) -> AlgopackMetrics: ...
