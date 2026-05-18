from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from alphaforge.core.schemas import FeatureSet, MarketRegime, MarketRegimeName


@dataclass
class MarketMap:
    """Aggregated cross-sectional market view for the 20-asset universe."""

    global_regime: MarketRegime
    regime_counts: Dict[str, int] = field(default_factory=dict)
    top_momentum: List[str] = field(default_factory=list)
    top_risk: List[str] = field(default_factory=list)
    sector_leaders: Dict[str, str] = field(default_factory=dict)
    no_data_symbols: List[str] = field(default_factory=list)

    @classmethod
    def build(
        cls,
        features: List[FeatureSet],
        global_regime: MarketRegime,
        sector_by_symbol: Dict[str, str],
        expected_symbols: List[str],
    ) -> "MarketMap":
        present = {f.symbol for f in features}
        regime_counts: Dict[str, int] = {}
        for f in features:
            key = str(f.regime)
            regime_counts[key] = regime_counts.get(key, 0) + 1

        ranked_momentum = sorted(features, key=lambda x: x.momentum_score, reverse=True)
        ranked_risk = sorted(features, key=lambda x: x.volatility, reverse=True)

        sector_best: Dict[str, FeatureSet] = {}
        for f in features:
            sector = sector_by_symbol.get(f.symbol, "unknown")
            current = sector_best.get(sector)
            if current is None or f.momentum_score > current.momentum_score:
                sector_best[sector] = f

        return cls(
            global_regime=global_regime,
            regime_counts=regime_counts,
            top_momentum=[f.symbol for f in ranked_momentum[:5]],
            top_risk=[f.symbol for f in ranked_risk[:5]],
            sector_leaders={sector: fs.symbol for sector, fs in sector_best.items()},
            no_data_symbols=[s for s in expected_symbols if s not in present],
        )

    def summary(self) -> str:
        return (
            f"global={self.global_regime.name}, leaders={self.top_momentum[:3]}, "
            f"risk={self.top_risk[:3]}, no_data={len(self.no_data_symbols)}"
        )
