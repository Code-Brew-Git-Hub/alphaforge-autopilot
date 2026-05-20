from __future__ import annotations

from typing import Any, Dict, List, Set

from alphaforge.core.schemas import Instrument, MarketSnapshot


class UniverseScanner:
    """Fixed 20-asset ArenaGo universe validation and normalization."""

    def __init__(self, universe_config: Dict[str, Any]) -> None:
        assets = universe_config.get("assets", [])
        self._configured: List[Instrument] = [
            Instrument(
                symbol=str(item["symbol"]),
                name=str(item.get("name", item["symbol"])),
                sector=str(item.get("sector", "unknown")),
            )
            for item in assets
        ]
        self.allowed_symbols: Set[str] = {inst.symbol for inst in self._configured}

    @property
    def instruments(self) -> List[Instrument]:
        return list(self._configured)

    def scan(self, snapshot: MarketSnapshot) -> List[Instrument]:
        snapshot_symbols = {inst.symbol for inst in snapshot.instruments}
        missing = self.allowed_symbols - snapshot_symbols
        if missing:
            # Keep configured universe; downstream modules handle missing candles.
            return self._configured
        return [inst for inst in self._configured if inst.symbol in snapshot_symbols] or self._configured

    def filter_candles(self, snapshot: MarketSnapshot) -> Dict[str, list]:
        return {
            symbol: candles
            for symbol, candles in snapshot.candles.items()
            if symbol in self.allowed_symbols
        }
