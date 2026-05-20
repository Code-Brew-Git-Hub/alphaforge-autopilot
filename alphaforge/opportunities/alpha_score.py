from __future__ import annotations

from alphaforge.core.schemas import FeatureSet, MarketRegimeName


class AlphaScore:
    """Explainable alpha score 0..100 from features."""

    def compute(self, features: FeatureSet) -> float:
        base = 30.0
        base += features.momentum_score * 30.0
        base += features.trend_score * 20.0
        base += min(features.volume_ratio, 2.0) * 7.5
        if features.regime == MarketRegimeName.TREND_UP:
            base += 8.0
        elif features.regime == MarketRegimeName.BREAKOUT:
            base += 6.0
        elif features.regime in {MarketRegimeName.HIGH_VOLATILITY, MarketRegimeName.LOW_LIQUIDITY}:
            base -= 15.0
        return round(max(0.0, min(100.0, base)), 2)
