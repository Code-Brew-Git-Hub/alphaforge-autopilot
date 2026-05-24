from __future__ import annotations
import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import os
import tempfile
from pathlib import Path

from alphaforge.brokers.mock import MockBroker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader
from alphaforge.core.schemas import DecisionTrace, Instrument
from alphaforge.memory.storage import build_storage


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.environ["ALPHAFORGE_DATA_DIR"] = tmp
        configs = ConfigLoader().load_all()
        assert "universe" in configs, "universe config missing"
        instrument = Instrument(symbol="SBER")
        assert instrument.symbol == "SBER"
        storage = build_storage(Path(tmp))
        broker = MockBroker(configs["universe"]["assets"], initial_cash=1_000_000)
        loop = AgentLoop(
            broker=broker,
            storage=storage,
            config=AgentLoopConfig(mode="mock", max_cycles=1, cycle_interval_seconds=0),
            configs=configs,
        )
        trace = loop.run_cycle()
        assert isinstance(trace, DecisionTrace)
        assert trace.cycle_id
        assert storage.latest_agent_status() is not None
        assert (Path(tmp) / "decision_traces" / "decision_traces.jsonl").exists()
        print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
