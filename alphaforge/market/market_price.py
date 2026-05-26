from __future__ import annotations

from typing import Mapping

from alphaforge.core.schemas import Candle

# ArenaGo snapshot uses this when there are no trades yet for a symbol.
ARENAGO_PLACEHOLDER_PRICE = 100.0


def should_replace_broker_price(broker_px: float, reference_close: float) -> bool:
    """True when broker quote is missing or clearly not MOEX last close."""
    if reference_close <= 0:
        return False
    if broker_px <= 0:
        return True
    if (
        abs(broker_px - ARENAGO_PLACEHOLDER_PRICE) < 0.01
        and reference_close > ARENAGO_PLACEHOLDER_PRICE * 1.25
    ):
        return True
    ratio = broker_px / reference_close
    return ratio < 0.5 or ratio > 2.0


def last_candle_close(candles: list[Candle]) -> float:
    if not candles:
        return 0.0
    close = float(candles[-1].close)
    return close if close > 0 else 0.0


def conservative_market_price(
    symbol: str,
    latest_prices: Mapping[str, float],
    candles_by_symbol: Mapping[str, list[Candle]] | None = None,
) -> float:
    """
    Price for sizing / caps: prefer the higher of broker quote and last candle close
    so stale low quotes do not inflate share count.
    """
    quote = float(latest_prices.get(symbol) or 0.0)
    ref = last_candle_close((candles_by_symbol or {}).get(symbol, []))
    if ref <= 0:
        return quote
    if quote <= 0:
        return ref
    return max(quote, ref)
