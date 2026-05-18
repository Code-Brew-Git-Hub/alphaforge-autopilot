from __future__ import annotations

from alphaforge.core.schemas import Instrument, PortfolioState
from alphaforge.portfolio.state import position_map


class CorrelationGuard:
    """Sector-based correlation guard until richer covariance data is available."""

    def __init__(self, max_same_sector_positions: int = 3) -> None:
        self.max_same_sector_positions = max_same_sector_positions

    def check(self, portfolio: PortfolioState, candidate: Instrument, instruments: list[Instrument]) -> tuple[bool, str]:
        sector_by_symbol = {instrument.symbol: instrument.sector for instrument in instruments}
        candidate_sector = candidate.sector
        positions = position_map(portfolio)
        same_sector_count = sum(1 for symbol in positions if sector_by_symbol.get(symbol) == candidate_sector)
        if same_sector_count >= self.max_same_sector_positions:
            return False, f"Слишком высокая концентрация в секторе {candidate_sector}"
        return True, "PASS"
