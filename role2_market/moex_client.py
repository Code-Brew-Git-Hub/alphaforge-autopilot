from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

from role2_market.config import settings
from role2_market.models import CandleBar


class MoexIssClient:
    """Thin client for MOEX ISS public API."""

    def __init__(self, base_url: str | None = None, timeout: float | None = None) -> None:
        self._base_url = (base_url or settings.iss_base_url).rstrip("/")
        self._timeout = timeout or settings.request_timeout_sec

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self._base_url}/{path.lstrip('/')}"
        with httpx.Client(timeout=self._timeout) as client:
            response = client.get(url, params=params or {})
            response.raise_for_status()
            return response.json()

    @staticmethod
    def _table(payload: dict[str, Any], key: str) -> list[dict[str, Any]]:
        block = payload.get(key, {})
        columns = block.get("columns", [])
        data = block.get("data", [])
        return [dict(zip(columns, row, strict=False)) for row in data]

    def fetch_candles(self, secid: str, limit: int | None = None) -> list[CandleBar]:
        limit = limit or settings.candle_lookback
        path = (
            f"engines/{settings.engine}/markets/{settings.market}/"
            f"boards/{settings.board}/securities/{secid}/candles.json"
        )
        payload = self._get(
            path,
            {
                "interval": settings.candle_interval,
                "from": 0,
                "iss.meta": "off",
                "iss.only": "candles",
            },
        )
        rows = self._table(payload, "candles")
        bars: list[CandleBar] = []
        for row in rows[-limit:]:
            bars.append(
                CandleBar(
                    begin=datetime.fromisoformat(str(row["begin"]).replace("Z", "+00:00")),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row.get("volume") or row.get("value") or 0),
                )
            )
        return bars

    def fetch_last_prices(self, secids: list[str]) -> dict[str, float]:
        if not secids:
            return {}
        path = (
            f"engines/{settings.engine}/markets/{settings.market}/"
            f"boards/{settings.board}/securities.json"
        )
        payload = self._get(path, {"securities": ",".join(secids), "iss.meta": "off"})
        rows = self._table(payload, "securities")
        prices: dict[str, float] = {}
        for row in rows:
            secid = str(row.get("SECID") or row.get("secid") or "")
            last = row.get("LAST") or row.get("last")
            if secid and last is not None:
                prices[secid] = float(last)
        return prices
