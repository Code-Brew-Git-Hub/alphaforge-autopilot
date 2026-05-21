from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from role2_market.paths import resolve_bus_dir
from role2_market.universe import load_competition_universe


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


settings = Role2Settings()
