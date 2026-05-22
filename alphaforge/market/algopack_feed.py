from __future__ import annotations

import logging

from role2_market.data_provider import build_market_client
from role2_market.market_data import AlgopackCapableClient

logger = logging.getLogger(__name__)


def fetch_algopack_for_symbols(symbols: list[str]) -> dict[str, dict]:
    """Load MOEX ALGOPACK Super Candles metrics for LLM / scoring (empty if no API key)."""
    unique = sorted({s.strip().upper() for s in symbols if s and s.strip()})
    if not unique:
        return {}

    client = build_market_client("auto")
    if not isinstance(client, AlgopackCapableClient):
        return {}

    out: dict[str, dict] = {}
    for secid in unique:
        try:
            metrics = client.fetch_algopack_metrics(secid)  # type: ignore[union-attr]
            out[secid] = metrics.model_dump(mode="json", exclude_none=True)
        except Exception as exc:
            logger.warning("ALGOPACK fetch failed for %s: %s", secid, exc)
    return out
