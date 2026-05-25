from __future__ import annotations

import math
import statistics
from typing import Dict, List

from alphaforge.core.schemas import Candle, FeatureSet, MarketRegimeName


class FeatureEngine:
    """Compute per-symbol features from OHLCV candles (no heavy ML)."""

    MIN_BARS = 6

    @staticmethod
    def _liquidity_score(volumes: list[float]) -> float:
        """Log-scale liquidity; works for MOEX-sized volumes and sandbox trade lots."""
        if not volumes:
            return 0.0
        window = volumes[-20:] if len(volumes) >= 20 else volumes
        avg = statistics.mean(window[-5:])
        return max(0.0, min(1.0, math.log10(avg + 1) / 7))

    def build(self, candles_by_symbol: Dict[str, List[Candle]]) -> List[FeatureSet]:
        features: List[FeatureSet] = []
        for symbol, candles in candles_by_symbol.items():
            if len(candles) < self.MIN_BARS:
                continue
            features.append(self._build_one(symbol, candles))
        return features

    def build_sparse(self, candles_by_symbol: Dict[str, List[Candle]], expected_symbols: list[str]) -> List[FeatureSet]:
        """Mark thin history symbols explicitly as NO_TRADE / low confidence."""
        sparse: List[FeatureSet] = []
        for symbol in expected_symbols:
            candles = candles_by_symbol.get(symbol, [])
            if not candles:
                continue
            if len(candles) >= self.MIN_BARS:
                continue
            last = candles[-1].close
            sparse.append(
                FeatureSet(
                    symbol=symbol,
                    last_price=round(last, 4),
                    return_1=0.0,
                    return_5=0.0,
                    volatility=0.0,
                    momentum_score=0.0,
                    trend_score=0.5,
                    volume_ratio=1.0,
                    liquidity_score=0.1,
                    spread_bps=50.0,
                    regime=MarketRegimeName.NO_TRADE,
                )
            )
        return sparse

    def _build_one(self, symbol: str, candles: List[Candle]) -> FeatureSet:
        closes = [c.close for c in candles]
        volumes = [c.volume for c in candles]
        last = closes[-1]
        prev = closes[-2]
        prev5 = closes[-6]
        ret1 = (last - prev) / prev if prev else 0.0
        ret5 = (last - prev5) / prev5 if prev5 else 0.0
        window = closes[-6:]
        avg = sum(window) / len(window)
        volatility = sum(abs(c - avg) / avg for c in window) / len(window) if avg else 0.0
        momentum = max(0.0, min(1.0, 0.5 + ret5 * 8))
        trend = max(0.0, min(1.0, 0.5 + ((last - avg) / avg * 10) if avg else 0.5))
        vol_hist = volumes[-6:-1]
        volume_ratio = volumes[-1] / (sum(vol_hist) / len(vol_hist)) if vol_hist and sum(vol_hist) else 1.0
        spread_bps = self._estimate_spread_bps(candles[-1])
        liquidity = self._liquidity_score(volumes)
        regime = self._infer_regime(ret5, volatility, volume_ratio)
        return FeatureSet(
            symbol=symbol,
            last_price=round(last, 4),
            return_1=round(ret1, 5),
            return_5=round(ret5, 5),
            volatility=round(volatility, 5),
            momentum_score=round(momentum, 4),
            trend_score=round(trend, 4),
            volume_ratio=round(volume_ratio, 4),
            liquidity_score=round(liquidity, 4),
            spread_bps=round(spread_bps, 2),
            regime=regime,
        )

    @staticmethod
    def _estimate_spread_bps(candle: Candle) -> float:
        mid = candle.close
        if mid <= 0:
            return 50.0
        return max(5.0, min(80.0, (candle.high - candle.low) / mid * 10_000))

    @staticmethod
    def _infer_regime(ret5: float, volatility: float, volume_ratio: float) -> MarketRegimeName:
        if volatility > 0.045:
            return MarketRegimeName.HIGH_VOLATILITY
        if volume_ratio < 0.35:
            return MarketRegimeName.LOW_LIQUIDITY
        if ret5 > 0.012:
            return MarketRegimeName.TREND_UP
        if ret5 < -0.012:
            return MarketRegimeName.TREND_DOWN
        if abs(ret5) > 0.02 and volume_ratio > 1.4:
            return MarketRegimeName.BREAKOUT
        if abs(ret5) < 0.004:
            return MarketRegimeName.RANGE
        return MarketRegimeName.UNKNOWN
