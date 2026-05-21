from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import httpx

from role2_market.config import settings
from role2_market.iss_tables import parse_iss_table
from role2_market.models import CandleBar


class MoexIssClient:
    """Thin client for MOEX ISS (public iss.moex.com or authenticated apim.moex.com)."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float | None = None,
        api_key: str | None = None,
    ) -> None:
        self._base_url = (base_url or settings.iss_base_url).rstrip("/")
        self._timeout = timeout or settings.request_timeout_sec
        self._api_key = (api_key or "").strip() or None

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self._base_url}/{path.lstrip('/')}"
        headers: dict[str, str] = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        with httpx.Client(timeout=self._timeout, headers=headers) as client:
            response = client.get(url, params=params or {})
            response.raise_for_status()
            return response.json()

    def fetch_candles(self, secid: str, limit: int | None = None) -> list[CandleBar]:
        limit = limit or settings.candle_lookback
        till = date.today()
        from_day = till - timedelta(days=max(limit + 15, settings.candle_lookback + 15))
        path = (
            f"engines/{settings.engine}/markets/{settings.market}/"
            f"boards/{settings.board}/securities/{secid}/candles.json"
        )
        payload = self._get(
            path,
            {
                "interval": settings.candle_interval,
                "from": from_day.isoformat(),
                "till": till.isoformat(),
                "iss.meta": "off",
            },
        )
        rows = parse_iss_table(payload, "candles")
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
        payload = self._get(
            path,
            {"securities": ",".join(secids), "iss.meta": "off", "iss.only": "marketdata"},
        )
        rows = parse_iss_table(payload, "marketdata")
        prices: dict[str, float] = {}
        for row in rows:
            secid = str(row.get("SECID") or row.get("secid") or "")
            last = row.get("LAST") or row.get("last") or row.get("LCURRENTPRICE")
            if secid and last is not None:
                prices[secid] = float(last)
        return prices
