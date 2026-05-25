from __future__ import annotations

import os

from alphaforge.ai.polza_client import chat_completions_url
from alphaforge.ai.settings import build_llm_router, resolve_ai_settings


def test_chat_completions_url_with_v1_suffix():
    assert chat_completions_url("https://polza.ai/api/v1") == "https://polza.ai/api/v1/chat/completions"
    assert chat_completions_url("https://polza.ai/api") == "https://polza.ai/api/v1/chat/completions"


def test_resolve_ai_settings_env_overrides_yaml(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "polza")
    monkeypatch.setenv("POLZA_MODEL", "openai/gpt-4o")
    settings = resolve_ai_settings({"ai": {"enabled": False, "provider": "openrouter", "model": "ignored"}})
    assert settings.enabled is True
    assert settings.provider == "polza"
    assert settings.model == "openai/gpt-4o"


def test_build_llm_router_disabled_by_default():
    router = build_llm_router(configs={"ai": {"enabled": False}})
    assert router.enabled is False
    result = router.complete("hello", task_type="test")
    assert result.fallback_used
    assert result.provider == "fallback"


def test_resolve_low_balance_llm_from_yaml():
    settings = resolve_ai_settings(
        {
            "ai": {
                "low_balance_llm": {
                    "enabled": True,
                    "threshold_rub": 300,
                    "provider": "openrouter",
                    "model": "openai/gpt-4o-mini",
                }
            }
        }
    )
    assert settings.low_balance_llm.enabled is True
    assert settings.low_balance_llm.threshold_rub == 300.0
    assert settings.low_balance_llm.model == "openai/gpt-4o-mini"
