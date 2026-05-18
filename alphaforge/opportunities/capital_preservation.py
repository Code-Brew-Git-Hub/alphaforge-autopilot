from __future__ import annotations

from alphaforge.core.schemas import FeatureSet


class CapitalPreservationScore:
    """Higher score = safer entry (0..100)."""

    def compute(self, features: FeatureSet) -> float:
        score = 100.0
        score -= min(features.volatility * 1000, 45.0)
        score -= min(features.spread_bps / 2.0, 25.0)
        score -= max(0.0, (1.2 - features.liquidity_score) * 20.0)
        if features.volume_ratio > 2.5:
            score -= 8.0
        return round(max(0.0, min(100.0, score)), 2)
