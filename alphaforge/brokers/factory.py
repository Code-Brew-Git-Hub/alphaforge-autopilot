from __future__ import annotations

import os

from alphaforge.brokers.arenago import ArenaGoBroker
from alphaforge.brokers.mock import MockBroker
from alphaforge.brokers.paper import PaperBroker
from alphaforge.core.schemas import Instrument

_VALID_MODES = frozenset({"mock", "paper", "sandbox"})


def resolve_run_mode(cli_mode: str | None, configs: dict) -> str:
    """CLI --mode wins, then ALPHAFORGE_MODE, then app.yaml mode, else mock."""
    env_mode = (os.getenv("ALPHAFORGE_MODE") or "").strip().lower()
    yaml_mode = str(configs.get("app", {}).get("mode", "mock") or "mock").strip().lower()
    for candidate in (cli_mode, env_mode, yaml_mode):
        if candidate and candidate in _VALID_MODES:
            return candidate
    return "mock"


def resolve_competition_stage(configs: dict) -> str:
    """ALPHAFORGE_STAGE overrides competition.yaml (use stage_2_autonomous on ArenaGo phase 2)."""
    env_stage = (os.getenv("ALPHAFORGE_STAGE") or "").strip()
    if env_stage:
        return env_stage
    return str(configs.get("competition", {}).get("stage", "stage_1_dev"))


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
        bot = (os.getenv("ARENAGO_BOT") or ag.get("bot") or "AlphaForge").strip()
        portfolio = (os.getenv("ARENAGO_PORTFOLIO") or ag.get("portfolio") or bot).strip()
        return ArenaGoBroker(
            api_key_env=str(ag.get("api_key_env", "SANDBOX_API_KEY")),
            api_base_url=str(
                os.getenv("ARENAGO_API_BASE_URL") or ag.get("api_base_url") or "https://arenago.ru"
            ).rstrip("/"),
            bot=bot,
            portfolio=portfolio,
            instruments=instruments,
            timeout_seconds=float(ag.get("timeout_seconds", 15)),
            max_retries=int(ag.get("max_retries", 4)),
            retry_backoff_seconds=float(ag.get("retry_backoff_seconds", 1.5)),
        )
    raise ValueError(f"Unsupported mode: {mode}")
