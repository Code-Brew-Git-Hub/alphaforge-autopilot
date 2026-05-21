from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class StrategyId(str, Enum):
    MOMENTUM = "momentum"
    MEAN_REVERSION = "mean_reversion"
    BREAKOUT = "breakout"
    HOLD = "hold"


class Side(str, Enum):
    LONG = "long"
    SHORT = "short"
    FLAT = "flat"


class CandleBar(BaseModel):
    begin: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


class AlgopackMetrics(BaseModel):
    """Latest Super Candles snapshot (5m aggregates, ``latest=1``)."""

    trade_disbalance: float | None = Field(None, description="(vol_b - vol_s) / vol, approx -1..1")
    buy_value_share: float | None = Field(None, ge=0, le=1, description="Share of buy value in total value")
    ob_imbalance_vol: float | None = Field(None, description="Order book volume imbalance at BBO")
    spread_bbo: float | None = Field(None, description="Bid-ask spread at BBO")


class MarketInstrumentSnapshot(BaseModel):
    secid: str
    last_price: float | None = None
    change_pct: float | None = None
    volatility_20d: float | None = None
    avg_volume_20d: float | None = None
    trend_strength: float | None = Field(None, description="Normalized -1..1 (down..up)")
    liquidity_score: float | None = Field(None, ge=0, le=1)
    algopack: AlgopackMetrics | None = None


class Role2Input(BaseModel):
    """Optional input from other agents (e.g. watchlist from Role 1)."""

    run_id: str | None = None
    as_of: datetime | None = None
    universe: list[str] = Field(default_factory=list)
    risk_budget: float = Field(1.0, ge=0, le=1, description="0..1 position sizing hint")
    preferred_strategies: list[StrategyId] = Field(default_factory=list)
    min_opportunity_score: float | None = Field(
        default=None,
        description="Override settings min score for tests / calibration (None = use settings default)",
    )


class Opportunity(BaseModel):
    secid: str
    side: Side
    score: float = Field(ge=0, le=1)
    rationale: str
    strategy_hint: StrategyId
    entry_zone: tuple[float, float] | None = None
    stop_loss_pct: float | None = None
    take_profit_pct: float | None = None


class StrategyAssignment(BaseModel):
    secid: str
    strategy_id: StrategyId
    side: Side
    weight: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    params: dict[str, float | int | str] = Field(default_factory=dict)
    notes: str = ""


class MarketStatePayload(BaseModel):
    agent: Literal["role2_market"] = "role2_market"
    run_id: str
    as_of: datetime
    board: str
    instruments: list[MarketInstrumentSnapshot]


class OpportunitiesPayload(BaseModel):
    agent: Literal["role2_market"] = "role2_market"
    run_id: str
    as_of: datetime
    opportunities: list[Opportunity]


class StrategyPlanPayload(BaseModel):
    agent: Literal["role2_market"] = "role2_market"
    run_id: str
    as_of: datetime
    assignments: list[StrategyAssignment]
    meta: dict[str, str | float | int] = Field(default_factory=dict)
