from __future__ import annotations

from typing import Dict, List

from alphaforge.core.schemas import FeatureSet


class SectorRotationBrain:
    """Rank sectors by average momentum and flag rotation opportunities."""

    def rank_sectors(
        self,
        features: List[FeatureSet],
        sector_by_symbol: Dict[str, str],
    ) -> Dict[str, float]:
        buckets: Dict[str, List[float]] = {}
        for f in features:
            sector = sector_by_symbol.get(f.symbol, "unknown")
            buckets.setdefault(sector, []).append(f.momentum_score)
        return {
            sector: round(sum(values) / len(values), 4)
            for sector, values in buckets.items()
            if values
        }

    def leading_sectors(self, sector_scores: Dict[str, float], top_n: int = 3) -> List[str]:
        return [s for s, _ in sorted(sector_scores.items(), key=lambda item: item[1], reverse=True)[:top_n]]
