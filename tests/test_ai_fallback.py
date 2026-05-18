from alphaforge.ai.provider_router import LLMProviderRouter


def test_llm_router_returns_fallback_when_disabled():
    result = LLMProviderRouter(enabled=False).complete("hello", task_type="decision_explanation")
    assert result.success
    assert result.fallback_used
    assert result.provider == "fallback"
