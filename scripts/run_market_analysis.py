from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alphaforge.brokers.mock import MockBroker
from alphaforge.core.config import ConfigLoader, resolve_data_dir
from alphaforge.bus_snapshot_export import export_bus_snapshot
from alphaforge.market_analysis_pipeline import MarketAnalysisPipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one MOEX market data cycle (market -> opportunities -> council)")
    parser.add_argument("--bus-dir", default="bus", help="Directory for JSON bus output")
    args = parser.parse_args()

    configs = ConfigLoader().load_all()
    data_dir = resolve_data_dir(configs)
    broker = MockBroker(
        assets=configs["universe"]["assets"],
        initial_cash=configs.get("portfolio", {}).get("initial_cash", 1_000_000),
    )
    cycle_id = "market-analysis-local-run"
    snapshot = broker.get_market_data(cycle_id)
    portfolio = broker.get_portfolio()
    pipeline = MarketAnalysisPipeline(configs)
    result = pipeline.process(snapshot, portfolio)
    out = export_bus_snapshot(result, cycle_id, bus_dir=args.bus_dir)
    print(f"Market analysis cycle complete. Features={len(result.features)} Opportunities={len(result.opportunities)}")
    print(f"Council votes={len(result.council_decisions)} Global regime={result.global_regime.name}")
    print(f"Exported: {out}")
    print(f"Data dir (agent storage): {data_dir}")


if __name__ == "__main__":
    main()
