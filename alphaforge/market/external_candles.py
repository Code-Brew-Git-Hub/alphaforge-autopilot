from __future__ import annotations

import logging
from typing import Dict, List

from alphaforge.core.schemas import Candle, MarketSnapshot
from alphaforge.market.market_price import should_replace_broker_price
from moex_market.config import settings as moex_settings
from moex_market.data_provider import build_market_client
from moex_market.models import CandleBar

logger = logging.getLogger(__name__)

DEFAULT_MIN_BARS = 6


def _bars_to_candles(symbol: str, bars: list[CandleBar]) -> list[Candle]:
    out: list[Candle] = []
    for bar in bars:
        close = float(bar.close)
        if close <= 0:
            continue
        open_ = float(bar.open) if bar.open > 0 else close
        high = float(bar.high) if bar.high > 0 else max(open_, close)
        low = float(bar.low) if bar.low > 0 else min(open_, close)
        out.append(
            Candle(
                symbol=symbol,
                timestamp=bar.begin,
                open=round(open_, 4),
                high=round(high, 4),
                low=round(low, 4),
                close=round(close, 4),
                volume=max(1.0, float(bar.volume)),
            )
        )
    return out


def enrich_snapshot_with_iss_candles(
    snapshot: MarketSnapshot,
    *,
    min_bars: int = DEFAULT_MIN_BARS,
    lookback: int | None = None,
    data_source: str | None = None,
    skip_mock: bool = True,
) -> MarketSnapshot:
    """
    Replace thin ArenaGo trade-derived candles with ISS daily history (via moex_market).

    ISS last close replaces broker quotes that are missing, ArenaGo stubs (100), or far from MOEX.
    """
    if skip_mock and snapshot.source == "mock":
        return snapshot

    symbols = [inst.symbol for inst in snapshot.instruments]
    if not symbols:
        symbols = sorted(snapshot.candles.keys())
    if not symbols:
        return snapshot

    lookback = lookback or moex_settings.candle_lookback
    source_label = (data_source or moex_settings.data_source).strip().lower()

    try:
        client = build_market_client(source_label)
    except ValueError as exc:
        logger.warning("ISS/ALGOPACK candle enrich skipped: %s", exc)
        return snapshot

    candles: Dict[str, List[Candle]] = dict(snapshot.candles)
    latest_prices = dict(snapshot.latest_prices)
    enriched = 0
    failed = 0
    # ArenaGo builds up to 20 flat bars when there are few trades — still replace with ISS history.
    force_iss = snapshot.source == "arenago" or snapshot.source.startswith("arenago+")

    for symbol in symbols:
        existing = candles.get(symbol, [])
        if not force_iss and len(existing) >= min_bars:
            continue
        try:
            bars = client.fetch_candles(symbol, limit=lookback)
        except Exception as exc:
            failed += 1
            logger.warning("ISS candle fetch failed for %s: %s", symbol, exc)
            continue
        converted = _bars_to_candles(symbol, bars)
        if len(converted) < min_bars:
            failed += 1
            logger.debug("ISS returned only %s bars for %s", len(converted), symbol)
            continue
        candles[symbol] = converted
        iss_close = float(converted[-1].close)
        broker_px = float(latest_prices.get(symbol) or 0.0)
        if should_replace_broker_price(broker_px, iss_close):
            latest_prices[symbol] = round(iss_close, 4)
        elif symbol not in latest_prices or latest_prices[symbol] <= 0:
            latest_prices[symbol] = round(iss_close, 4)
        enriched += 1

    if enriched == 0:
        return snapshot

    new_source = snapshot.source
    if "iss" not in new_source and "algopack" not in new_source:
        new_source = f"{snapshot.source}+iss_candles"

    logger.info(
        "Enriched market snapshot with ISS candles: %s symbols ok, %s failed (lookback=%s, source=%s)",
        enriched,
        failed,
        lookback,
        source_label,
    )
    return snapshot.model_copy(
        update={
            "candles": candles,
            "latest_prices": latest_prices,
            "source": new_source,
        }
    )
