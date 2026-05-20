from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Role2Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MOEX_ROLE2_", env_file=".env", extra="ignore")

    iss_base_url: str = "https://iss.moex.com/iss"
    board: str = "TQBR"
    engine: str = "stock"
    market: str = "shares"
    default_universe: list[str] = Field(
        default_factory=lambda: ["SBER", "GAZP", "LKOH", "GMKN", "YNDX", "ROSN", "NVTK", "TATN"]
    )
    candle_interval: int = 24
    candle_lookback: int = 60
    min_history_bars: int = 30
    bus_dir: Path = Path("bus")
    request_timeout_sec: float = 20.0
    max_opportunities: int = 10
    min_opportunity_score: float = 0.35


settings = Role2Settings()
