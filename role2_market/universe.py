from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

# Organizer list uses LKH; MOEX/ArenaGo ticker is LKOH (see configs/universe.yaml).
COMPETITION_TICKERS = (
    "LKOH",
    "SBER",
    "ROSN",
    "GAZP",
    "VTBR",
    "YDEX",
    "PLZL",
    "T",
    "NVTK",
    "X5",
    "GMKN",
    "MGNT",
    "ALRS",
    "AFLT",
    "CHMF",
    "NLMK",
    "MOEX",
    "SNGSP",
    "MTSS",
    "PIKK",
)


@lru_cache(maxsize=1)
def load_competition_universe(config_dir: str | Path | None = None) -> list[str]:
    """Load hackathon universe symbols from configs/universe.yaml."""
    root = Path(config_dir or os.getenv("ALPHAFORGE_CONFIG_DIR", "configs"))
    path = root / "universe.yaml"
    if path.is_file():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        assets = data.get("assets") or []
        symbols = [str(item["symbol"]).strip().upper() for item in assets if item.get("symbol")]
        if len(symbols) == 20:
            return symbols
    return list(COMPETITION_TICKERS)
