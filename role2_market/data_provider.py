from __future__ import annotations

from role2_market.algopack_client import AlgopackClient
from role2_market.config import settings
from role2_market.market_data import MarketDataClient
from role2_market.moex_client import MoexIssClient


def build_market_client(source: str | None = None) -> MarketDataClient:
    """
    Create a market data client.

    - ``iss`` — public ISS (no API key)
    - ``algopack`` — MOEX ALGOPACK via apim.moex.com (requires API key)
    - ``auto`` — ALGOPACK when a key is configured, otherwise ISS
    """
    src = (source or settings.data_source).strip().lower()
    if src == "auto":
        src = "algopack" if settings.algopack_api_key else "iss"
    if src == "algopack":
        return AlgopackClient()
    if src == "iss":
        return MoexIssClient()
    raise ValueError(f"Unknown data source '{source}'. Use: auto, iss, algopack")
