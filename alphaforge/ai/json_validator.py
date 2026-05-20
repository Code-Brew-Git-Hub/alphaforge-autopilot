from __future__ import annotations

import json
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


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
