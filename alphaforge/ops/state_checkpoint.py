from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from alphaforge.core.schemas import TurnoverState


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TradingCoreCheckpoint(BaseModel):
    version: int = 3
    saved_at: str = Field(default_factory=_utc_iso)
    cycle_index: int = 0
    last_cycle_id: Optional[str] = None
    turnover_state: Optional[dict[str, Any]] = None
    drawdown_state: Optional[dict[str, Any]] = None
    wash_trade_state: Optional[dict[str, Any]] = None
    strategy_weights: Optional[dict[str, float]] = None
    overtrading_times: Optional[list[str]] = None
    consecutive_failures: int = 0
    safe_mode_remaining_cycles: int = 0


@dataclass
class StateCheckpointWriter:
    root: Path

    def path(self) -> Path:
        return self.root / "trading_core_state.json"

    def save(self, checkpoint: TradingCoreCheckpoint) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.path().write_text(checkpoint.model_dump_json(indent=2), encoding="utf-8")

    def load(self) -> Optional[TradingCoreCheckpoint]:
        p = self.path()
        if not p.exists():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        return TradingCoreCheckpoint.model_validate(data)


def turnover_from_dict(data: dict[str, Any]) -> TurnoverState:
    return TurnoverState.model_validate(data)
