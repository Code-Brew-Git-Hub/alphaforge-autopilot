from __future__ import annotations

from pathlib import Path

from alphaforge.brokers.mock import MockBroker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader
from alphaforge.memory.storage import build_storage
from alphaforge.ops.state_checkpoint import StateCheckpointWriter, TradingCoreCheckpoint


def test_checkpoint_roundtrip(tmp_path: Path):
    writer = StateCheckpointWriter(tmp_path)
    ckpt = TradingCoreCheckpoint(cycle_index=3, turnover_state={"target_rub": 10.0, "current_rub": 2.0, "progress": 0.2})
    writer.save(ckpt)
    loaded = writer.load()
    assert loaded is not None
    assert loaded.cycle_index == 3
    assert loaded.turnover_state is not None
    assert loaded.turnover_state["current_rub"] == 2.0


def test_agent_restores_turnover(tmp_path: Path):
    writer = StateCheckpointWriter(tmp_path / "state_checkpoints")
    writer.save(TradingCoreCheckpoint(cycle_index=0, turnover_state={"target_rub": 100.0, "current_rub": 40.0, "progress": 0.4}))

    configs = ConfigLoader().load_all()
    storage = build_storage(tmp_path)
    broker = MockBroker(configs["universe"]["assets"])
    loop = AgentLoop(broker, storage, AgentLoopConfig(mode="mock", max_cycles=0, cycle_interval_seconds=0))
    assert loop.turnover_state.current_rub == 40.0
