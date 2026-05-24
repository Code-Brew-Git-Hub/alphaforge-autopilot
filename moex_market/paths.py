from __future__ import annotations

import os
from pathlib import Path


def resolve_bus_dir(preferred: Path | str | None = None) -> Path:
    """
    MOEX market data JSON bus output directory.

    Uses /data/bus in deployment (ALPHAFORGE_DATA_DIR), else repo ./bus locally.
    """
    if preferred is not None and str(preferred) not in {"", "bus"}:
        return Path(preferred)
    data_root = os.getenv("ALPHAFORGE_DATA_DIR", "").strip()
    if data_root:
        return Path(data_root) / "bus"
    return Path("bus")
