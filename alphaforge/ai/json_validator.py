from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


def extract_json_text(content: str) -> str:
    text = content.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        return fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text


class JSONValidator:
    def parse_json(self, content: str) -> tuple[bool, dict[str, Any] | None, str | None]:
        try:
            return True, json.loads(content), None
        except json.JSONDecodeError as exc:
            return False, None, str(exc)

    def validate_model(self, content: str, model: type[T]) -> tuple[bool, T | None, str | None]:
        ok, payload, error = self.parse_json(content)
        if not ok or payload is None:
            return False, None, error
        try:
            return True, model.model_validate(payload), None
        except ValidationError as exc:
            return False, None, str(exc)
