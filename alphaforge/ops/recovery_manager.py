from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Optional

from alphaforge.competition.wash_trade_tracker import WashTradeTracker
from alphaforge.core.schemas import TurnoverState
from alphaforge.memory.storage import Storage
from alphaforge.ops.state_checkpoint import StateCheckpointWriter, TradingCoreCheckpoint, turnover_from_dict
from alphaforge.portfolio.drawdown_tracker import DrawdownTracker

if TYPE_CHECKING:
    from alphaforge.execution.engine import ExecutionEngine

logger = logging.getLogger(__name__)


class RecoveryManager:
    """Loads and persists trading-core state under /data/state_checkpoints."""

    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.writer = StateCheckpointWriter(storage.checkpoints_dir)

    def load_turnover(self, default: TurnoverState) -> TurnoverState:
        ckpt = self.writer.load()
        if not ckpt or not ckpt.turnover_state:
            return default
        try:
            return turnover_from_dict(ckpt.turnover_state)
        except Exception as exc:
            logger.warning("Failed to restore turnover from checkpoint: %s", exc)
            return default

    def load_cycle_index(self) -> int:
        ckpt = self.writer.load()
        return int(ckpt.cycle_index) if ckpt else 0

    def restore_engine(self, engine: Optional["ExecutionEngine"]) -> None:
        ckpt = self.writer.load()
        if not ckpt or engine is None:
            return
        engine.consecutive_failures = int(ckpt.consecutive_failures)
        engine.safe_mode_remaining_cycles = int(ckpt.safe_mode_remaining_cycles)

    def load_drawdown(self, default: DrawdownTracker | None = None) -> DrawdownTracker:
        ckpt = self.writer.load()
        if not ckpt or not ckpt.drawdown_state:
            return default or DrawdownTracker()
        return DrawdownTracker.from_dict(ckpt.drawdown_state)

    def load_wash_tracker(self, default: WashTradeTracker | None = None) -> WashTradeTracker:
        ckpt = self.writer.load()
        if not ckpt or not ckpt.wash_trade_state:
            return default or WashTradeTracker()
        return WashTradeTracker.from_dict(ckpt.wash_trade_state)

    def save(
        self,
        *,
        cycle_index: int,
        turnover: TurnoverState,
        engine: Optional["ExecutionEngine"] = None,
        last_cycle_id: Optional[str] = None,
        drawdown: DrawdownTracker | None = None,
        wash_tracker: WashTradeTracker | None = None,
    ) -> None:
        ckpt = TradingCoreCheckpoint(
            cycle_index=cycle_index,
            last_cycle_id=last_cycle_id,
            turnover_state=turnover.model_dump(mode="json"),
            drawdown_state=drawdown.to_dict() if drawdown else None,
            wash_trade_state=wash_tracker.to_dict() if wash_tracker else None,
            consecutive_failures=engine.consecutive_failures if engine else 0,
            safe_mode_remaining_cycles=engine.safe_mode_remaining_cycles if engine else 0,
        )
        self.writer.save(ckpt)
        logger.debug(
            "Checkpoint saved cycle_index=%s turnover_rub=%.2f safe_mode_cycles=%s",
            cycle_index,
            turnover.current_rub,
            ckpt.safe_mode_remaining_cycles,
        )
