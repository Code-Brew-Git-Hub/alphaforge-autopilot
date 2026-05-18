from __future__ import annotations

import argparse
import logging

from alphaforge.brokers.arenago import ArenaGoBroker
from alphaforge.brokers.mock import MockBroker
from alphaforge.brokers.paper import PaperBroker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader, resolve_data_dir
from alphaforge.core.logger import setup_logging
from alphaforge.memory.storage import build_storage


def build_broker(mode: str, configs: dict):
    assets = configs["universe"]["assets"]
    initial_cash = configs.get("portfolio", {}).get("initial_cash", 1_000_000)
    if mode == "mock":
        return MockBroker(assets=assets, initial_cash=initial_cash)
    if mode == "paper":
        return PaperBroker(assets=assets, initial_cash=initial_cash)
    if mode == "sandbox":
        return ArenaGoBroker(api_key_env=configs.get("arenago", {}).get("api_key_env", "SANDBOX_API_KEY"))
    raise ValueError(f"Unsupported mode: {mode}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["mock", "paper", "sandbox"], default="mock")
    parser.add_argument("--cycles", type=int, default=None)
    parser.add_argument("--interval", type=int, default=None)
    args = parser.parse_args()

    loader = ConfigLoader()
    configs = loader.load_all()
    setup_logging(configs.get("app", {}).get("log_level", "INFO"))
    data_dir = resolve_data_dir(configs)
    storage = build_storage(data_dir)
    broker = build_broker(args.mode, configs)
    config = AgentLoopConfig(
        mode=args.mode,
        stage=configs.get("competition", {}).get("stage", "stage_1_dev"),
        cycle_interval_seconds=args.interval or configs.get("app", {}).get("cycle_interval_seconds", 10),
        max_cycles=args.cycles if args.cycles is not None else configs.get("app", {}).get("max_cycles"),
        base_position_fraction=configs.get("portfolio", {}).get("base_position_fraction", 0.10),
        max_position_size=configs.get("risk_constitution", {}).get("max_position_size", 0.20),
        max_total_exposure=configs.get("risk_constitution", {}).get("max_total_exposure", 0.85),
        min_reward_risk=configs.get("risk_constitution", {}).get("min_reward_risk", 1.5),
        turnover_target_rub=configs.get("competition", {}).get("turnover_target_rub", 10_000_000),
    )
    logging.getLogger(__name__).info("Starting AlphaForge mode=%s data_dir=%s", args.mode, data_dir)
    AgentLoop(broker=broker, storage=storage, config=config, configs=configs).run_forever()


if __name__ == "__main__":
    main()
