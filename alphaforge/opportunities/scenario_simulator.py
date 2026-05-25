from __future__ import annotations

from alphaforge.core.schemas import FeatureSet


class ScenarioSimulator:
    """Lightweight deterministic scenario estimate (no ML)."""

    def expected_return(self, features: FeatureSet) -> float:
        base = features.return_5
        if features.momentum_score > 0.65:
            base += 0.004
        if features.volatility > 0.04:
            base -= 0.003
        return round(base, 5)

    def risk_reward(self, features: FeatureSet, expected_return: float) -> float:
        risk = max(0.006, features.volatility, features.spread_bps / 25_000)
        reward = max(
            abs(expected_return),
            1.0 + features.return_5 * 40,
            features.momentum_score * 0.5 + features.trend_score * 0.3,
        )
        return round(min(10.0, max(0.5, reward / risk)), 2)
