from __future__ import annotations

import argparse
import logging
import os
import signal
import sys

from alphaforge.brokers.arenago import ArenaGoBroker
from alphaforge.brokers.mock import MockBroker
from alphaforge.brokers.paper import PaperBroker
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader, load_env_file, resolve_data_dir
from alphaforge.core.logger import setup_logging
from alphaforge.core.schemas import Instrument
from alphaforge.execution.engine import ExecutionEngineConfig
from alphaforge.memory.storage import build_storage

_log = logging.getLogger(__name__)


def build_broker(mode: str, configs: dict):
    assets = configs["universe"]["assets"]
    initial_cash = configs.get("portfolio", {}).get("initial_cash", 1_000_000)
    if mode == "mock":
        return MockBroker(assets=assets, initial_cash=initial_cash)
    if mode == "paper":
        return PaperBroker(assets=assets, initial_cash=initial_cash)
    if mode == "sandbox":
        ag = configs.get("arenago", {})
        instruments = [
            Instrument(
                symbol=item["symbol"],
                name=item.get("name", item["symbol"]),
                sector=item.get("sector", "unknown"),
            )
            for item in assets
        ]
        bot = str(ag.get("bot", "AlphaForge"))
        portfolio = str(ag.get("portfolio", bot))
        return ArenaGoBroker(
            api_key_env=str(ag.get("api_key_env", "SANDBOX_API_KEY")),
            api_base_url=str(ag.get("api_base_url", "https://arenago.ru")),
            bot=bot,
            portfolio=portfolio,
            instruments=instruments,
            timeout_seconds=float(ag.get("timeout_seconds", 15)),
            max_retries=int(ag.get("max_retries", 4)),
            retry_backoff_seconds=float(ag.get("retry_backoff_seconds", 1.5)),
        )
    raise ValueError(f"Unsupported mode: {mode}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["mock", "paper", "sandbox"], default="mock")
    parser.add_argument("--cycles", type=int, default=None)
    parser.add_argument("--interval", type=int, default=None)
    args = parser.parse_args()
    load_env_file()
    if args.mode == "sandbox" and not os.getenv("SANDBOX_API_KEY"):
        raise SystemExit(
            "SANDBOX_API_KEY is required for --mode sandbox. "
            "Set it in .env or the environment (ArenaGo profile → API Token Generation)."
        )

    loader = ConfigLoader()
    configs = loader.load_all()
    setup_logging(configs.get("app", {}).get("log_level", "INFO"))
    data_dir = resolve_data_dir(configs)
    storage = build_storage(data_dir)
    broker = build_broker(args.mode, configs)
    config = AgentLoopConfig(
        mode=args.mode,
        stage=configs.get("competition", {}).get("stage", "stage_1_dev"),
        cycle_interval_seconds=args.interval if args.interval is not None else configs.get("app", {}).get("cycle_interval_seconds", 10),
        max_cycles=args.cycles if args.cycles is not None else configs.get("app", {}).get("max_cycles"),
        base_position_fraction=configs.get("portfolio", {}).get("base_position_fraction", 0.10),
        max_position_size=configs.get("risk_constitution", {}).get("max_position_size", 0.20),
        max_total_exposure=configs.get("risk_constitution", {}).get("max_total_exposure", 0.85),
        min_reward_risk=configs.get("risk_constitution", {}).get("min_reward_risk", 1.5),
        turnover_target_rub=configs.get("competition", {}).get("turnover_target_rub", 10_000_000),
    )
    app_cfg = configs.get("app", {})
    execution_config = ExecutionEngineConfig(
        submit_retries=int(app_cfg.get("execution_submit_retries", 3)),
        retry_sleep_seconds=float(app_cfg.get("execution_retry_sleep_seconds", 1.0)),
        safe_mode_threshold=int(app_cfg.get("execution_safe_mode_threshold", 5)),
        safe_mode_cooldown_cycles=int(app_cfg.get("execution_safe_mode_cooldown_cycles", 3)),
    )
    agent = AgentLoop(
        broker=broker,
        storage=storage,
        config=config,
        execution_config=execution_config,
    )

    def _graceful_shutdown(signum: int, _frame: object) -> None:
        _log.info("Signal %s received; finishing current cycle then exit", signum)
        agent.config.max_cycles = agent.cycle_index

    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _graceful_shutdown)
    signal.signal(signal.SIGINT, _graceful_shutdown)

    _log.info("Starting AlphaForge mode=%s data_dir=%s", args.mode, data_dir)
    try:
        agent.run_forever()
    except KeyboardInterrupt:
        _log.info("Interrupted; last checkpoint should be in %s", data_dir)
        sys.exit(0)


if __name__ == "__main__":
    main()
