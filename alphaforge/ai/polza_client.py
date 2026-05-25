from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

from alphaforge.core.schemas import LLMResult

_TRADE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "enum": ["BUY", "SELL", "REDUCE", "CLOSE", "HOLD", "ADD", "REJECT"],
        },
        "symbol": {"type": ["string", "null"]},
        "quantity": {"type": "integer", "minimum": 0},
        "reason": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["action", "quantity", "reason", "confidence"],
    "additionalProperties": False,
}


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


def balance_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/v1"):
        return f"{base}/balance"
    return f"{base}/v1/balance"


def parse_balance_amount(payload: dict[str, Any]) -> float | None:
    raw = payload.get("amount")
    if raw is None:
        return None
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return None


def _coerce_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts)
    if isinstance(value, dict):
        for key in ("text", "content", "value"):
            nested = value.get(key)
            if isinstance(nested, str):
                return nested
    return str(value)


def extract_assistant_content(choice: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Read assistant text from OpenAI/Polza/GLM response shapes."""
    message = choice.get("message") or {}
    content = _coerce_text(message.get("content"))
    reasoning_content = _coerce_text(message.get("reasoning_content"))
    reasoning = _coerce_text(message.get("reasoning"))
    finish_reason = choice.get("finish_reason")

    debug = {
        "finish_reason": finish_reason,
        "content_len": len(content),
        "reasoning_content_len": len(reasoning_content),
        "reasoning_len": len(reasoning),
    }

    if content.strip():
        return content, debug

    for candidate in (reasoning_content, reasoning):
        if not candidate.strip():
            continue
        match = re.search(r"\{[\s\S]*\}", candidate)
        if match:
            return match.group(0), {**debug, "content_source": "reasoning_json"}
        return candidate, {**debug, "content_source": "reasoning_text"}

    return "", debug


def build_trading_payload(model: str, messages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "model": model,
        "messages": messages,
        "temperature": 0,
        "max_completion_tokens": 512,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "trade_decision",
                "strict": True,
                "schema": _TRADE_JSON_SCHEMA,
            },
        },
        # GLM-4.7 and other reasoning models may return empty `content` unless reasoning is off.
        "reasoning": {"effort": "none", "enabled": False},
        "thinking": {"type": "disabled"},
    }


class PolzaClient:
    def __init__(self, config: PolzaClientConfig | None = None) -> None:
        self.config = config or PolzaClientConfig()
        self.api_key = os.getenv(self.config.api_key_env)

    def fetch_balance_rub(self) -> tuple[float | None, str | None]:
        if not self.api_key:
            return None, "Missing POLZA_API_KEY"
        try:
            with httpx.Client(timeout=min(self.config.timeout_seconds, 10.0)) as client:
                response = client.get(
                    balance_url(self.config.base_url),
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
            balance = parse_balance_amount(payload)
            if balance is None:
                return None, f"Unexpected balance payload: {payload!r}"
            return balance, None
        except Exception as exc:  # noqa: BLE001 - balance probe must not break trading loop.
            return None, str(exc)

    def complete(self, prompt: str, task_type: str = "generic") -> LLMResult:
        if not self.api_key:
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=False, error="Missing POLZA_API_KEY")
        messages: list[dict[str, str]] = [{"role": "user", "content": prompt}]
        request_payload: dict[str, Any]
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
            request_payload = build_trading_payload(self.config.model, messages)
        else:
            request_payload = {"model": self.config.model, "messages": messages}
        try:
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                response = client.post(
                    chat_completions_url(self.config.base_url),
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=request_payload,
                )
                response.raise_for_status()
                response_payload: dict[str, Any] = response.json()
            choice = (response_payload.get("choices") or [{}])[0]
            content, debug = extract_assistant_content(choice)
            metadata = {"raw": response_payload, "extract": debug}
            if not content.strip():
                finish_reason = debug.get("finish_reason") or "unknown"
                return LLMResult(
                    provider="polza",
                    model=self.config.model,
                    task_type=task_type,
                    success=False,
                    error=(
                        f"Empty assistant content (finish_reason={finish_reason}, "
                        f"reasoning_content_len={debug.get('reasoning_content_len', 0)})"
                    ),
                    metadata=metadata,
                )
            return LLMResult(
                provider="polza",
                model=self.config.model,
                task_type=task_type,
                success=True,
                content=content,
                metadata=metadata,
            )
        except Exception as exc:  # noqa: BLE001 - provider failures must not break trading loop.
            return LLMResult(provider="polza", model=self.config.model, task_type=task_type, success=False, error=str(exc))
