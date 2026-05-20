from __future__ import annotations

from typing import Dict, List

from alphaforge.core.schemas import FeatureSet, MarketRegime, MarketRegimeName


class RegimeDetector:
    """Market regime per symbol + global session regime."""

    def detect_symbol(self, features: FeatureSet) -> MarketRegime:
        confidence = 0.55 + min(0.35, abs(features.trend_score - 0.5))
        if features.regime == MarketRegimeName.NO_TRADE:
            confidence = 0.9
        reason = (
            f"ret5={features.return_5:.3f}, vol={features.volatility:.3f}, "
            f"momentum={features.momentum_score:.2f}, volume_ratio={features.volume_ratio:.2f}"
        )
        return MarketRegime(name=features.regime, confidence=round(min(1.0, confidence), 3), reason=reason)

    def detect_global(self, features: List[FeatureSet]) -> MarketRegime:
        if not features:
            return MarketRegime(name=MarketRegimeName.NO_TRADE, confidence=1.0, reason="no_features")
        no_trade = sum(1 for f in features if f.regime == MarketRegimeName.NO_TRADE)
        if no_trade / len(features) > 0.5:
            return MarketRegime(
                name=MarketRegimeName.NO_TRADE,
                confidence=0.85,
                reason=f"majority NO_TRADE ({no_trade}/{len(features)})",
            )
        up = sum(1 for f in features if f.regime == MarketRegimeName.TREND_UP)
        down = sum(1 for f in features if f.regime == MarketRegimeName.TREND_DOWN)
        high_vol = sum(1 for f in features if f.regime == MarketRegimeName.HIGH_VOLATILITY)
        total = len(features)
        if high_vol / total > 0.45:
            return MarketRegime(
                name=MarketRegimeName.HIGH_VOLATILITY,
                confidence=0.8,
                reason=f"{high_vol}/{total} symbols in HIGH_VOLATILITY",
            )
        if up > down * 1.5 and up >= 6:
            return MarketRegime(name=MarketRegimeName.TREND_UP, confidence=0.75, reason=f"bullish breadth {up}/{total}")
        if down > up * 1.5 and down >= 6:
            return MarketRegime(name=MarketRegimeName.TREND_DOWN, confidence=0.75, reason=f"bearish breadth {down}/{total}")
        return MarketRegime(name=MarketRegimeName.RANGE, confidence=0.6, reason="mixed breadth")

    def detect_all(self, features: List[FeatureSet]) -> Dict[str, MarketRegime]:
        return {f.symbol: self.detect_symbol(f) for f in features}
