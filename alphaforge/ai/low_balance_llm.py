from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LowBalanceLLMConfig:
    """Alternate LLM when Polza balance is below threshold_rub."""

    enabled: bool = False
    threshold_rub: float = 300.0
    provider: str = "openrouter"
    model: str = "meta-llama/llama-3.3-70b"
    base_url: str = "https://openrouter.ai/api/v1"
    api_key_env: str = "OPENROUTER_API_KEY"
