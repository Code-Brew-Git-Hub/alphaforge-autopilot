from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Mapping

from alphaforge.ai.llm_budget_guard import LLMBudgetGuard
from alphaforge.ai.low_balance_llm import LowBalanceLLMConfig
from alphaforge.ai.openrouter_client import OpenRouterClient
from alphaforge.ai.polza_client import PolzaClient, PolzaClientConfig
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.market.session_state import TradingSessionStateMachine


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_str(name: str, default: str | None = None) -> str | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip()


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
    use_polza_balance: bool = True
    balance_refresh_seconds: float = 30.0
    min_balance_rub: float = 1.0
    low_balance_llm: LowBalanceLLMConfig = LowBalanceLLMConfig()


def _resolve_low_balance_llm(ai_cfg: dict[str, Any]) -> LowBalanceLLMConfig:
    raw = dict(ai_cfg.get("low_balance_llm") or {})
    return LowBalanceLLMConfig(
        enabled=_env_bool("LLM_LOW_BALANCE_ENABLED", bool(raw.get("enabled", False))),
        threshold_rub=_env_float("LLM_LOW_BALANCE_THRESHOLD_RUB", float(raw.get("threshold_rub", 300))),
        provider=(_env_str("LLM_LOW_BALANCE_PROVIDER") or str(raw.get("provider", "openrouter"))).strip().lower(),
        model=(_env_str("LLM_LOW_BALANCE_MODEL") or str(raw.get("model", "meta-llama/llama-3.3-70b"))).strip(),
        base_url=(
            _env_str("LLM_LOW_BALANCE_BASE_URL") or str(raw.get("base_url", "https://openrouter.ai/api/v1"))
        ).strip(),
        api_key_env=(
            _env_str("LLM_LOW_BALANCE_API_KEY_ENV") or str(raw.get("api_key_env", "OPENROUTER_API_KEY"))
        ).strip(),
    )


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
        use_polza_balance=_env_bool("LLM_USE_POLZA_BALANCE", bool(ai_cfg.get("use_polza_balance", True))),
        balance_refresh_seconds=_env_float(
            "LLM_BALANCE_REFRESH_SECONDS", float(ai_cfg.get("balance_refresh_seconds", 30))
        ),
        min_balance_rub=_env_float("LLM_MIN_BALANCE_RUB", float(ai_cfg.get("min_balance_rub", 1))),
        low_balance_llm=_resolve_low_balance_llm(ai_cfg),
    )


def build_llm_router(settings: AISettings | None = None, configs: Mapping[str, Mapping[str, Any]] | None = None) -> LLMProviderRouter:
    settings = settings or resolve_ai_settings(configs)
    timeout = settings.trading_timeout_seconds if settings.controls_trading else settings.timeout_seconds
    polza_config = PolzaClientConfig(
        base_url=settings.base_url,
        model=settings.model,
        timeout_seconds=timeout,
    )
    polza = PolzaClient(polza_config)
    balance_fetcher = None
    if settings.use_polza_balance and settings.provider == "polza":
        balance_fetcher = polza.fetch_balance_rub
    budget_guard = LLMBudgetGuard(
        budget_limit_rub=settings.budget_limit_rub,
        balance_fetcher=balance_fetcher,
        balance_refresh_seconds=settings.balance_refresh_seconds,
        min_balance_rub=settings.min_balance_rub,
    )
    openrouter = OpenRouterClient(model=settings.openrouter_model)
    low_balance_client = _build_low_balance_client(settings, timeout=timeout)
    return LLMProviderRouter(
        enabled=settings.enabled,
        provider=settings.provider,
        budget_guard=budget_guard,
        polza_client=polza,
        openrouter_client=openrouter,
        low_balance_llm=settings.low_balance_llm,
        low_balance_client=low_balance_client,
        estimated_cost_rub=settings.estimated_cost_rub,
        session_sm=TradingSessionStateMachine(),
    )


def _build_low_balance_client(settings: AISettings, *, timeout: float) -> PolzaClient | None:
    cfg = settings.low_balance_llm
    if not cfg.enabled:
        return None
    if cfg.provider == "openrouter":
        return OpenRouterClient(api_key_env=cfg.api_key_env, model=cfg.model)
    if cfg.provider == "polza":
        return PolzaClient(
            PolzaClientConfig(
                base_url=cfg.base_url,
                model=cfg.model,
                timeout_seconds=timeout,
            )
        )
    return None
