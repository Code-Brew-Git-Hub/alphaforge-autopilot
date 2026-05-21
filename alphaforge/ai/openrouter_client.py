from __future__ import annotations

from alphaforge.ai.polza_client import PolzaClient, PolzaClientConfig


class OpenRouterClient(PolzaClient):
    def __init__(self, api_key_env: str = "OPENROUTER_API_KEY", model: str = "meta-llama/llama-3.3-70b") -> None:
        super().__init__(
            PolzaClientConfig(
                api_key_env=api_key_env,
                base_url="https://openrouter.ai/api/v1",
                model=model,
            )
        )
