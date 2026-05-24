from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from alphaforge.market_analysis_result import MarketAnalysisResult


def export_bus_snapshot(result: MarketAnalysisResult, cycle_id: str, bus_dir: Path | str = "bus") -> Path:
    """Write MOEX market data outputs for Portfolio / Risk agents (JSON bus)."""
    root = Path(bus_dir)
    root.mkdir(parents=True, exist_ok=True)

    payload: dict[str, Any] = {
        "cycle_id": cycle_id,
        "agent": "moex_market",
        "global_regime": result.global_regime.model_dump(mode="json"),
        "market_map_summary": result.market_map_summary,
        "rejections": result.rejections,
        "features": [f.model_dump(mode="json") for f in result.features],
        "opportunities": [o.model_dump(mode="json") for o in result.opportunities],
        "council_decisions": [c.model_dump(mode="json") for c in result.council_decisions],
        "sector_scores": result.sector_scores,
        "session": result.session_snapshot,
        "volatility_shocks": result.volatility_shocks,
    }

    tagged = root / f"market_snapshot_{cycle_id}.json"
    latest = root / "market_snapshot_latest.json"
    body = json.dumps(payload, ensure_ascii=False, indent=2)
    tagged.write_text(body, encoding="utf-8")
    latest.write_text(body, encoding="utf-8")
    return latest
