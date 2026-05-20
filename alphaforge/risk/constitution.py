from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from alphaforge.core.schemas import RiskConstitution


class RiskConstitutionLoader:
    @staticmethod
    def from_dict(payload: dict[str, Any]) -> RiskConstitution:
        allowed = RiskConstitution.model_fields.keys()
        filtered = {key: value for key, value in payload.items() if key in allowed}
        return RiskConstitution(**filtered)

    @staticmethod
    def from_yaml(path: str | Path) -> RiskConstitution:
        payload = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        return RiskConstitutionLoader.from_dict(payload)
