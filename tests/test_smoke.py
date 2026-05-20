from pathlib import Path

from alphaforge.brokers.mock import MockBroker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader
from alphaforge.memory.storage import build_storage


def test_mock_agent_cycle(tmp_path: Path):
    configs = ConfigLoader().load_all()
    storage = build_storage(tmp_path)
    broker = MockBroker(configs["universe"]["assets"])
    loop = AgentLoop(
        broker,
        storage,
        AgentLoopConfig(mode="mock", max_cycles=1, cycle_interval_seconds=0),
        configs=configs,
    )
    trace = loop.run_cycle()
    assert trace.cycle_id
    assert trace.agent_status is not None
    assert storage.latest_agent_status() is not None
    assert (tmp_path / "decision_traces" / "decision_traces.jsonl").exists()
