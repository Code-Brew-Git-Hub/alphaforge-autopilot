from __future__ import annotations

import math
import statistics
from datetime import datetime, timezone

from role2_market.config import settings
from role2_market.models import CandleBar, MarketInstrumentSnapshot
from role2_market.moex_client import MoexIssClient


def _pct_change(a: float, b: float) -> float:
  if a == 0:
    return 0.0
  return (b - a) / a * 100.0


def _volatility(closes: list[float]) -> float:
  if len(closes) < 2:
    return 0.0
  returns = [(closes[i] / closes[i - 1] - 1.0) for i in range(1, len(closes))]
  return statistics.pstdev(returns) * math.sqrt(252) * 100


def _trend_strength(closes: list[float], window: int = 20) -> float:
  if len(closes) < window + 1:
    return 0.0
  recent = closes[-window:]
  slope = (recent[-1] - recent[0]) / max(recent[0], 1e-9)
  return max(-1.0, min(1.0, slope * 5))


def _liquidity_score(volumes: list[float]) -> float:
  if not volumes:
    return 0.0
  avg = statistics.mean(volumes[-20:]) if len(volumes) >= 20 else statistics.mean(volumes)
  # Heuristic normalization for TQBR liquid names
  return max(0.0, min(1.0, math.log10(avg + 1) / 7))


class MarketAnalyzer:
  def __init__(self, client: MoexIssClient | None = None) -> None:
    self._client = client or MoexIssClient()

  def analyze_universe(self, secids: list[str]) -> list[MarketInstrumentSnapshot]:
    last_prices = self._client.fetch_last_prices(secids)
    snapshots: list[MarketInstrumentSnapshot] = []

    for secid in secids:
      bars = self._client.fetch_candles(secid)
      if len(bars) < settings.min_history_bars:
        snapshots.append(
          MarketInstrumentSnapshot(
            secid=secid,
            last_price=last_prices.get(secid),
          )
        )
        continue

      closes = [b.close for b in bars]
      volumes = [b.volume for b in bars]
      change_pct = _pct_change(closes[-2], closes[-1]) if len(closes) >= 2 else 0.0

      snapshots.append(
        MarketInstrumentSnapshot(
          secid=secid,
          last_price=last_prices.get(secid, closes[-1]),
          change_pct=round(change_pct, 4),
          volatility_20d=round(_volatility(closes[-21:]), 4),
          avg_volume_20d=round(statistics.mean(volumes[-20:]), 2),
          trend_strength=round(_trend_strength(closes), 4),
          liquidity_score=round(_liquidity_score(volumes), 4),
        )
      )

    return snapshots

  @staticmethod
  def now_utc() -> datetime:
    return datetime.now(timezone.utc)
