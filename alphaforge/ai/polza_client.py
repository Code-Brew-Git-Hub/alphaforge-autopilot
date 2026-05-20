from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx

from alphaforge.core.schemas import LLMResult


@dataclass
class PolzaClientConfig:
    api_key_env: str = "POLZA_API_KEY"
    base_url: str = "https://api.polza.ai"
    model: str = "open-source-model"
    timeout_seconds: float = 8.0


class PolzaClient:
    def __init__(self, config: PolzaClientConfig | None = None) -> None:
        self.config = config or PolzaClientConfig()
        self.api_key = os.getenv(self.config.api_key_env)

    def complete(self, prompt: str, task_type: str = "generic") -> LLMResult:
        if not self.api_key:
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=False, error="Missing POLZA_API_KEY")
        try:
            # API endpoint is intentionally isolated here; adjust after final Polza docs are confirmed.
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                response = client.post(
                    f"{self.config.base_url.rstrip('/')}/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": self.config.model, "messages": [{"role": "user", "content": prompt}]},
                )
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
            content = payload.get("choices", [{}])[0].get("message", {}).get("content", "")
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=True, content=content, metadata={"raw": payload})
        except Exception as exc:  # noqa: BLE001 - provider failures must not break trading loop.
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=False, error=str(exc))
