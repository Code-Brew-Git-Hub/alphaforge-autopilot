from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Mapping

from alphaforge.ai.llm_budget_guard import LLMBudgetGuard
from alphaforge.ai.openrouter_client import OpenRouterClient
from alphaforge.ai.polza_client import PolzaClient, PolzaClientConfig
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.market.session_state import TradingSessionStateMachine


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


@dataclass(frozen=True)
class AISettings:
    enabled: bool = False
    controls_trading: bool = True
    provider: str = "polza"
    base_url: str = "https://polza.ai/api/v1"
    model: str = "meta-llama/llama-3.3-70b"
    openrouter_model: str = "meta-llama/llama-3.3-70b"
    timeout_seconds: float = 8.0
    trading_timeout_seconds: float = 30.0
    budget_limit_rub: float = 6000.0
    estimated_cost_rub: float = 1.0


def resolve_ai_settings(configs: Mapping[str, Mapping[str, Any]] | None = None) -> AISettings:
    ai_cfg = dict((configs or {}).get("ai") or {})
    return AISettings(
        enabled=_env_bool("LLM_ENABLED", bool(ai_cfg.get("enabled", False))),
        controls_trading=_env_bool("LLM_CONTROLS_TRADING", bool(ai_cfg.get("controls_trading", True))),
        provider=(os.getenv("LLM_PROVIDER") or str(ai_cfg.get("provider", "polza"))).strip().lower(),
        base_url=(os.getenv("POLZA_BASE_URL") or str(ai_cfg.get("base_url", "https://polza.ai/api/v1"))).strip(),
        model=(os.getenv("POLZA_MODEL") or str(ai_cfg.get("model", "meta-llama/llama-3.3-70b"))).strip(),
        openrouter_model=(
            os.getenv("OPENROUTER_MODEL") or str(ai_cfg.get("openrouter_model", "meta-llama/llama-3.3-70b"))
        ).strip(),
        timeout_seconds=_env_float("LLM_TIMEOUT_SECONDS", float(ai_cfg.get("timeout_seconds", 8))),
        trading_timeout_seconds=_env_float(
            "LLM_TRADING_TIMEOUT_SECONDS", float(ai_cfg.get("trading_timeout_seconds", 30))
        ),
        budget_limit_rub=_env_float("LLM_BUDGET_LIMIT_RUB", float(ai_cfg.get("budget_limit_rub", 6000))),
        estimated_cost_rub=_env_float("LLM_ESTIMATED_COST_RUB", float(ai_cfg.get("estimated_cost_rub", 1))),
    )


def build_llm_router(settings: AISettings | None = None, configs: Mapping[str, Mapping[str, Any]] | None = None) -> LLMProviderRouter:
    settings = settings or resolve_ai_settings(configs)
    budget_guard = LLMBudgetGuard(budget_limit_rub=settings.budget_limit_rub)
    timeout = settings.trading_timeout_seconds if settings.controls_trading else settings.timeout_seconds
    polza_config = PolzaClientConfig(
        base_url=settings.base_url,
        model=settings.model,
        timeout_seconds=timeout,
    )
    polza = PolzaClient(polza_config)
    openrouter = OpenRouterClient(model=settings.openrouter_model)
    return LLMProviderRouter(
        enabled=settings.enabled,
        provider=settings.provider,
        budget_guard=budget_guard,
        polza_client=polza,
        openrouter_client=openrouter,
        estimated_cost_rub=settings.estimated_cost_rub,
        session_sm=TradingSessionStateMachine(),
    )
