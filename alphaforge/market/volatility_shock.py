from __future__ import annotations

from dataclasses import dataclass

from alphaforge.core.schemas import FeatureSet, MarketRegimeName


@dataclass(frozen=True)
class VolatilityShock:
    symbol: str
    severity: float
    reason: str


class VolatilityShockDetector:
    """Flag abrupt volatility expansion vs recent baseline."""

    def detect(self, features: list[FeatureSet], threshold: float = 0.05) -> list[VolatilityShock]:
        shocks: list[VolatilityShock] = []
        for f in features:
            if f.volatility >= threshold or f.regime == MarketRegimeName.HIGH_VOLATILITY:
                severity = min(1.0, f.volatility / max(threshold, 1e-6))
                shocks.append(
                    VolatilityShock(
                        symbol=f.symbol,
                        severity=round(severity, 3),
                        reason=f"volatility={f.volatility:.3f}, regime={f.regime}",
                    )
                )
        return shocks
