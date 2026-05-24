from pathlib import Path

from alphaforge.brokers.mock import MockBroker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader
from alphaforge.memory.storage import build_storage


def test_agent_cycle_uses_market_analysis_pipeline(tmp_path: Path):
    configs = ConfigLoader().load_all()
    storage = build_storage(tmp_path)
    broker = MockBroker(configs["universe"]["assets"])
    loop = AgentLoop(
        broker,
        storage,
        AgentLoopConfig(mode="mock", max_cycles=0, cycle_interval_seconds=0),
        configs=configs,
    )
    assert loop.market_analysis_pipeline is not None
    trace = loop.run_cycle()
    assert trace.top_opportunities
    assert (tmp_path / "bus" / "market_snapshot_latest.json").exists()
