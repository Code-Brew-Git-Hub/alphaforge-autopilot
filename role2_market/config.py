from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from role2_market.paths import resolve_bus_dir
from role2_market.universe import load_competition_universe

_ALGOPACK_KEY_ENV_NAMES = (
    "ALGOPACK_API_KEY",
    "MOEX_ALGOPACK_API_KEY",
    "MOEX_ROLE2_ALGOPACK_API_KEY",
)


def _algopack_key_from_env() -> str | None:
    for name in _ALGOPACK_KEY_ENV_NAMES:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return None


def role2_yaml_overrides() -> dict[str, Any]:
    """Values from configs/role2.yaml; env vars still override via Role2Settings."""
    config_dir = Path(os.getenv("ALPHAFORGE_CONFIG_DIR", "configs"))
    path = config_dir / "role2.yaml"
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    if not isinstance(raw, dict):
        return {}

    out: dict[str, Any] = {}
    if raw.get("data_source") is not None and not os.getenv("MOEX_ROLE2_DATA_SOURCE", "").strip():
        out["data_source"] = str(raw["data_source"]).strip().lower()
    if _algopack_key_from_env() is None:
        key = raw.get("algopack_api_key")
        if key is not None:
            stripped = str(key).strip()
            out["algopack_api_key"] = stripped or None
    return out


class Role2Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MOEX_ROLE2_",
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    iss_base_url: str = "https://iss.moex.com/iss"
    algopack_base_url: str = "https://apim.moex.com/iss"
    algopack_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "ALGOPACK_API_KEY",
            "MOEX_ALGOPACK_API_KEY",
            "MOEX_ROLE2_ALGOPACK_API_KEY",
        ),
    )
    data_source: Literal["auto", "iss", "algopack"] = "auto"
    board: str = "TQBR"
    engine: str = "stock"
    market: str = "shares"
    default_universe: list[str] = Field(default_factory=load_competition_universe)
    candle_interval: int = 24
    candle_lookback: int = 60
    min_history_bars: int = 30
    bus_dir: Path = Field(default_factory=lambda: resolve_bus_dir())
    request_timeout_sec: float = 20.0
    max_opportunities: int = 10
    min_opportunity_score: float = 0.35


settings = Role2Settings(**role2_yaml_overrides())
