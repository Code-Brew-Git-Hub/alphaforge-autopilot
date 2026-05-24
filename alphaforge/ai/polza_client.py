from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx

from alphaforge.core.schemas import LLMResult


@dataclass
class PolzaClientConfig:
    api_key_env: str = "POLZA_API_KEY"
    base_url: str = "https://polza.ai/api/v1"
    model: str = "openai/gpt-4o-mini"
    timeout_seconds: float = 8.0


def chat_completions_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


class PolzaClient:
    def __init__(self, config: PolzaClientConfig | None = None) -> None:
        self.config = config or PolzaClientConfig()
        self.api_key = os.getenv(self.config.api_key_env)

    def complete(self, prompt: str, task_type: str = "generic") -> LLMResult:
        if not self.api_key:
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=False, error="Missing POLZA_API_KEY")
        messages: list[dict[str, str]] = [{"role": "user", "content": prompt}]
        payload: dict[str, Any] = {"model": self.config.model, "messages": messages}
        if task_type == "trading_decision":
            messages.insert(
                0,
                {
                    "role": "system",
                    "content": (
                        "Ответь только валидным JSON-объектом с полями "
                        "action, symbol, quantity, reason, confidence. Без markdown."
                    ),
                },
            )
            payload["response_format"] = {"type": "json_object"}
        try:
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                response = client.post(
                    chat_completions_url(self.config.base_url),
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=payload,
                )
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
            content = payload.get("choices", [{}])[0].get("message", {}).get("content", "")
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=True, content=content, metadata={"raw": payload})
        except Exception as exc:  # noqa: BLE001 - provider failures must not break trading loop.
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=False, error=str(exc))
