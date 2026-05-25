from __future__ import annotations

import argparse
import logging
import os
import signal
import sys

from alphaforge.brokers.factory import build_broker, resolve_competition_stage, resolve_run_mode
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader, load_env_file, resolve_data_dir
from alphaforge.core.logger import setup_logging
from alphaforge.execution.engine import ExecutionEngineConfig
from alphaforge.memory.storage import build_storage

_log = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AlphaForge trading agent. For ArenaGo use --mode sandbox (or set ALPHAFORGE_MODE=sandbox)."
    )
    parser.add_argument(
        "--mode",
        choices=["mock", "paper", "sandbox"],
        default=None,
        help="Broker mode. If omitted: ALPHAFORGE_MODE env, then app.yaml mode, then mock.",
    )
    parser.add_argument("--cycles", type=int, default=None)
    parser.add_argument("--interval", type=int, default=None)
    args = parser.parse_args()
    load_env_file()

    loader = ConfigLoader()
    configs = loader.load_all()
    mode = resolve_run_mode(args.mode, configs)

    if mode == "sandbox" and not os.getenv("SANDBOX_API_KEY"):
        raise SystemExit(
            "SANDBOX_API_KEY is required for ArenaGo (sandbox mode). "
            "Set it in the environment (GitLab variable SANDBOX_API_KEY / ArenaGo → API Token Generation)."
        )

    setup_logging(configs.get("app", {}).get("log_level", "INFO"))
    data_dir = resolve_data_dir(configs)
    storage = build_storage(data_dir)
    broker = build_broker(mode, configs)
    stage = resolve_competition_stage(configs)
    config = AgentLoopConfig(
        mode=mode,
        stage=stage,
        cycle_interval_seconds=args.interval if args.interval is not None else configs.get("app", {}).get("cycle_interval_seconds", 10),
        max_cycles=args.cycles if args.cycles is not None else configs.get("app", {}).get("max_cycles"),
        base_position_fraction=configs.get("portfolio", {}).get("base_position_fraction", 0.10),
        max_position_size=configs.get("risk_constitution", {}).get("max_position_size", 0.20),
        max_total_exposure=configs.get("risk_constitution", {}).get("max_total_exposure", 0.85),
        min_reward_risk=configs.get("risk_constitution", {}).get("min_reward_risk", 1.25),
        turnover_target_rub=configs.get("competition", {}).get("turnover_target_rub", 10_000_000),
    )
    app_cfg = configs.get("app", {})
    execution_config = ExecutionEngineConfig(
        submit_retries=int(app_cfg.get("execution_submit_retries", 3)),
        retry_sleep_seconds=float(app_cfg.get("execution_retry_sleep_seconds", 1.0)),
        safe_mode_threshold=int(app_cfg.get("execution_safe_mode_threshold", 5)),
        safe_mode_cooldown_cycles=int(app_cfg.get("execution_safe_mode_cooldown_cycles", 3)),
    )
    llm_router = AgentLoop.build_llm_router_from_configs(configs)
    if llm_router.enabled:
        from alphaforge.ai.settings import resolve_ai_settings

        ai = resolve_ai_settings(configs)
        polza_key = llm_router.polza.api_key
        _log.info(
            "LLM enabled provider=%s model=%s controls_trading=%s polza_key=%s",
            llm_router.primary_provider,
            llm_router.polza.config.model,
            ai.controls_trading,
            f"set(len={len(polza_key)})" if polza_key else "MISSING",
        )
    agent = AgentLoop(
        broker=broker,
        storage=storage,
        config=config,
        configs=configs,
        execution_config=execution_config,
        llm_router=llm_router,
    )

    def _graceful_shutdown(signum: int, _frame: object) -> None:
        _log.info("Signal %s received; finishing current cycle then exit", signum)
        agent.config.max_cycles = agent.cycle_index

    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _graceful_shutdown)
    signal.signal(signal.SIGINT, _graceful_shutdown)

    _log.info("Starting AlphaForge mode=%s stage=%s data_dir=%s", mode, stage, data_dir)
    try:
        agent.run_forever()
    except KeyboardInterrupt:
        _log.info("Interrupted; last checkpoint should be in %s", data_dir)
        sys.exit(0)


if __name__ == "__main__":
    main()
