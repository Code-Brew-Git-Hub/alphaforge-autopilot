from __future__ import annotations

from pathlib import Path

from alphaforge.brokers.mock import MockBroker
from alphaforge.competition.wash_trade_tracker import WashTradeTracker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader
from alphaforge.core.schemas import OrderResult, OrderSide, OrderStatus, TurnoverState
from alphaforge.memory.storage import build_storage
from alphaforge.ops.recovery_manager import RecoveryManager
from alphaforge.ops.state_checkpoint import StateCheckpointWriter, TradingCoreCheckpoint
from alphaforge.portfolio.drawdown_tracker import DrawdownTracker


def test_checkpoint_persists_wash_and_drawdown(tmp_path: Path):
    storage = build_storage(tmp_path)
    writer = StateCheckpointWriter(storage.checkpoints_dir)
    wash = WashTradeTracker()
    wash.record(
        OrderResult(
            client_order_id="a",
            symbol="SBER",
            side=OrderSide.BUY,
            requested_quantity=1,
            filled_quantity=1,
            avg_fill_price=100.0,
            status=OrderStatus.FILLED,
        )
    )
    drawdown = DrawdownTracker()
    drawdown.update(1_000_000)
    drawdown.update(900_000)
    writer.save(
        TradingCoreCheckpoint(
            cycle_index=2,
            turnover_state={"target_rub": 10_000_000, "current_rub": 0, "progress": 0},
            drawdown_state=drawdown.to_dict(),
            wash_trade_state=wash.to_dict(),
        )
    )

    recovery = RecoveryManager(storage)
    restored_wash = recovery.load_wash_tracker()
    restored_dd = recovery.load_drawdown()
    assert len(restored_wash._fills) == 1
    assert restored_dd.day_start_value == 1_000_000
    assert restored_dd.last_value == 900_000


def test_agent_restores_wash_tracker(tmp_path: Path):
    writer = StateCheckpointWriter(tmp_path / "state_checkpoints")
    wash = WashTradeTracker()
    wash.record(
        OrderResult(
            client_order_id="b",
            symbol="GAZP",
            side=OrderSide.SELL,
            requested_quantity=2,
            filled_quantity=2,
            avg_fill_price=50.0,
            status=OrderStatus.FILLED,
        )
    )
    writer.save(
        TradingCoreCheckpoint(
            cycle_index=1,
            turnover_state={"target_rub": 100.0, "current_rub": 10.0, "progress": 0.1},
            wash_trade_state=wash.to_dict(),
        )
    )

    configs = ConfigLoader().load_all()
    storage = build_storage(tmp_path)
    broker = MockBroker(configs["universe"]["assets"])
    loop = AgentLoop(
        broker,
        storage,
        AgentLoopConfig(mode="mock", max_cycles=0, cycle_interval_seconds=0),
        configs=configs,
    )
    assert len(loop.wash_tracker._fills) == 1
    assert loop.wash_tracker._fills[0][0] == "GAZP"
