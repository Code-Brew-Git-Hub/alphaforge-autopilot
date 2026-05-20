from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from alphaforge.core.schemas import FeatureSet, MarketRegimeName


@dataclass(frozen=True)
class PlaybookRule:
    min_momentum: float = 0.45
    max_volatility: float = 0.08
    min_liquidity: float = 0.35
    preferred_regimes: tuple[MarketRegimeName, ...] = (
        MarketRegimeName.TREND_UP,
        MarketRegimeName.RANGE,
        MarketRegimeName.BREAKOUT,
    )


DEFAULT_PLAYBOOK = PlaybookRule()

SECTOR_PLAYBOOKS: Dict[str, PlaybookRule] = {
    "oil_gas": PlaybookRule(min_momentum=0.42, max_volatility=0.10, min_liquidity=0.40),
    "banks": PlaybookRule(min_momentum=0.48, max_volatility=0.07, min_liquidity=0.50),
    "metals_mining": PlaybookRule(min_momentum=0.44, max_volatility=0.09, min_liquidity=0.38),
    "technology": PlaybookRule(min_momentum=0.50, max_volatility=0.12, min_liquidity=0.35),
    "retail": PlaybookRule(min_momentum=0.46, max_volatility=0.08, min_liquidity=0.40),
}


class AssetPlaybooks:
    """Sector/symbol-specific thresholds for market regime playbooks."""

    def __init__(self, sector_by_symbol: Dict[str, str] | None = None) -> None:
        self._sector_by_symbol = sector_by_symbol or {}

    def sector_for(self, symbol: str) -> str:
        return self._sector_by_symbol.get(symbol, "unknown")

    def rule_for(self, symbol: str) -> PlaybookRule:
        return SECTOR_PLAYBOOKS.get(self.sector_for(symbol), DEFAULT_PLAYBOOK)

    def passes_playbook(self, features: FeatureSet, sector: str) -> tuple[bool, str]:
        rule = SECTOR_PLAYBOOKS.get(sector, DEFAULT_PLAYBOOK)
        if features.momentum_score < rule.min_momentum:
            return False, f"momentum below playbook ({features.momentum_score:.2f} < {rule.min_momentum})"
        if features.volatility > rule.max_volatility:
            return False, f"volatility above playbook ({features.volatility:.3f} > {rule.max_volatility})"
        if features.liquidity_score < rule.min_liquidity:
            return False, f"liquidity below playbook ({features.liquidity_score:.2f} < {rule.min_liquidity})"
        if features.regime not in rule.preferred_regimes:
            return False, f"regime {features.regime} not preferred"
        return True, "playbook_ok"
