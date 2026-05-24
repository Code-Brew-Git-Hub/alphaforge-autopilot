from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from alphaforge.core.schemas import (
    CouncilDecision,
    FeatureSet,
    MarketRegime,
    Opportunity,
)


@dataclass
class MarketAnalysisResult:
    """Output bundle from MarketAnalysisPipeline (shared to avoid import cycles with bus_snapshot_export)."""

    features: List[FeatureSet]
    opportunities: List[Opportunity]
    council_decisions: List[CouncilDecision]
    global_regime: MarketRegime
    market_map_summary: str = ""
    rejections: List[str] = field(default_factory=list)
    sector_scores: Dict[str, float] = field(default_factory=dict)
    session_snapshot: Dict[str, Any] = field(default_factory=dict)
    volatility_shocks: List[Dict[str, Any]] = field(default_factory=list)
    symbol_regimes: Dict[str, MarketRegime] = field(default_factory=dict)
