from __future__ import annotations

from datetime import date
from typing import Any

import httpx

from moex_market.config import settings
from moex_market.iss_tables import parse_iss_table
from moex_market.models import AlgopackMetrics, CandleBar
from moex_market.moex_client import MoexIssClient


class AlgopackClient(MoexIssClient):
    """
    MOEX ALGOPACK client: Super Candles via apim.moex.com, daily candles via public ISS.

    Requires API key from data.moex.com (hackathon access via algopack@moex.com).
    """

    _EQ_PATH = "datashop/algopack/eq"

    def __init__(self, api_key: str | None = None, base_url: str | None = None, timeout: float | None = None) -> None:
        key = (api_key or settings.algopack_api_key or "").strip()
        if not key:
            raise ValueError(
                "ALGOPACK API key is required. Set algopack_api_key in configs/market_data.yaml "
                "or ALGOPACK_API_KEY / MOEX_MARKET_ALGOPACK_API_KEY in the environment"
            )
        super().__init__(
            base_url=base_url or settings.algopack_base_url,
            timeout=timeout,
            api_key=key,
        )
        self._iss_public = MoexIssClient(base_url=settings.iss_base_url, timeout=timeout)

    def fetch_candles(self, secid: str, limit: int | None = None) -> list[CandleBar]:
        return self._iss_public.fetch_candles(secid, limit=limit)

    def fetch_last_prices(self, secids: list[str]) -> dict[str, float]:
        return self._iss_public.fetch_last_prices(secids)

    def _fetch_metric_latest(self, metric: str, secid: str, *, on_date: date | None = None) -> dict[str, Any] | None:
        path = f"{self._EQ_PATH}/{metric}/{secid}.json"
        params = {"date": (on_date or date.today()).isoformat(), "latest": 1}
        payload = self._get(path, params)
        rows = parse_iss_table(payload, "data")
        return rows[-1] if rows else None

    def fetch_algopack_metrics(self, secid: str) -> AlgopackMetrics:
        trade = self._fetch_metric_latest("tradestats", secid) or {}
        book = self._fetch_metric_latest("obstats", secid) or {}
        return AlgopackMetrics(
            trade_disbalance=_as_float(trade.get("disb")),
            buy_value_share=_buy_value_share(trade),
            ob_imbalance_vol=_as_float(book.get("imbalance_vol_bbo")),
            spread_bbo=_as_float(book.get("spread_bbo")),
        )


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _buy_value_share(trade: dict[str, Any]) -> float | None:
    val_b = _as_float(trade.get("val_b"))
    val_s = _as_float(trade.get("val_s"))
    if val_b is None or val_s is None:
        return None
    total = val_b + val_s
    if total <= 0:
        return None
    return round(val_b / total, 4)
