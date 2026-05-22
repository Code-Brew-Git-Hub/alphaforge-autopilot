from __future__ import annotations

import logging

from role2_market.algopack_client import AlgopackClient
from role2_market.config import settings
from role2_market.market_data import MarketDataClient
from role2_market.moex_client import MoexIssClient

logger = logging.getLogger(__name__)
_warned_iss_fallback = False


def _warn_iss_fallback_no_algopack_key() -> None:
    global _warned_iss_fallback
    if _warned_iss_fallback:
        return
    _warned_iss_fallback = True
    logger.warning(
        "ALGOPACK API key is not set; using free public MOEX ISS. "
        "Set algopack_api_key in configs/role2.yaml or "
        "ALGOPACK_API_KEY / MOEX_ROLE2_ALGOPACK_API_KEY in the environment."
    )


def build_market_client(source: str | None = None) -> MarketDataClient:
    """
    Create a market data client.

    - ``iss`` — public ISS (no API key)
    - ``algopack`` — MOEX ALGOPACK via apim.moex.com (requires API key)
    - ``auto`` — ALGOPACK when a key is configured, otherwise ISS
    """
    src = (source or settings.data_source).strip().lower()
    if src == "auto":
        if settings.algopack_api_key:
            src = "algopack"
        else:
            _warn_iss_fallback_no_algopack_key()
            src = "iss"
    if src == "algopack":
        return AlgopackClient()
    if src == "iss":
        return MoexIssClient()
    raise ValueError(f"Unknown data source '{source}'. Use: auto, iss, algopack")
