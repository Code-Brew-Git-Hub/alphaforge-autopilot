from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, use_enum_values=True)


class TradeAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    ADD = "ADD"
    REDUCE = "REDUCE"
    CLOSE = "CLOSE"
    TAKE_PROFIT = "TAKE_PROFIT"
    REJECT = "REJECT"


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class OrderStatus(str, Enum):
    NEW = "NEW"
    SUBMITTED = "SUBMITTED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    REJECTED = "REJECTED"
    CANCELED = "CANCELED"
    FAILED = "FAILED"


class MarketRegimeName(str, Enum):
    TREND_UP = "TREND_UP"
    TREND_DOWN = "TREND_DOWN"
    RANGE = "RANGE"
    BREAKOUT = "BREAKOUT"
    HIGH_VOLATILITY = "HIGH_VOLATILITY"
    LOW_LIQUIDITY = "LOW_LIQUIDITY"
    NO_TRADE = "NO_TRADE"
    UNKNOWN = "UNKNOWN"


class CompetitionStage(str, Enum):
    STAGE_1_DEV = "stage_1_dev"
    STAGE_2_AUTONOMOUS = "stage_2_autonomous"
    STAGE_3_REVIEW = "stage_3_review"


class RiskMode(str, Enum):
    DEFENSE = "DEFENSE"
    NORMAL = "NORMAL"
    OPPORTUNITY = "OPPORTUNITY"
    LOCKDOWN = "LOCKDOWN"


class Instrument(StrictModel):
    symbol: str
    name: str = ""
    sector: str = "unknown"
    lot_size: int = 1
    min_price_step: float = 0.01
    is_tradable: bool = True


class Candle(StrictModel):
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

    @field_validator("open", "high", "low", "close")
    @classmethod
    def positive_price(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("price must be positive")
        return value


class MarketSnapshot(StrictModel):
    cycle_id: str
    timestamp: datetime = Field(default_factory=utc_now)
    instruments: List[Instrument]
    latest_prices: Dict[str, float]
    candles: Dict[str, List[Candle]] = Field(default_factory=dict)
    source: str = "mock"


class FeatureSet(StrictModel):
    symbol: str
    last_price: float
    return_1: float = 0.0
    return_5: float = 0.0
    volatility: float = 0.0
    momentum_score: float = 0.0
    trend_score: float = 0.0
    volume_ratio: float = 1.0
    liquidity_score: float = 1.0
    spread_bps: float = 10.0
    regime: MarketRegimeName = MarketRegimeName.UNKNOWN


class MarketRegime(StrictModel):
    name: MarketRegimeName
    confidence: float = Field(ge=0, le=1, default=0.5)
    reason: str = ""


class TradeThesis(StrictModel):
    symbol: str
    hypothesis: str
    invalidation_conditions: List[str] = Field(default_factory=list)
    expected_scenario: str = ""


class Opportunity(StrictModel):
    symbol: str
    action_candidate: TradeAction
    alpha_score: float = Field(ge=0, le=100)
    capital_preservation_score: float = Field(ge=0, le=100, default=50)
    expected_return: float = 0.0
    risk_reward: float = 0.0
    thesis: Optional[TradeThesis] = None
    reasons: List[str] = Field(default_factory=list)
    risk_flags: List[str] = Field(default_factory=list)
    blocked: bool = False


class StrategySignal(StrictModel):
    strategy_name: str
    symbol: str
    action: TradeAction
    confidence: float = Field(ge=0, le=1)
    reason: str
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None


class CouncilDecision(StrictModel):
    symbol: str
    final_action: TradeAction
    confidence: float = Field(ge=0, le=1)
    conflict_level: str = "LOW"
    signals: List[StrategySignal] = Field(default_factory=list)
    reason: str = ""


class Position(StrictModel):
    symbol: str
    quantity: int = 0
    avg_price: float = 0.0
    market_price: float = 0.0
    pnl: float = 0.0
    weight: float = 0.0


class PortfolioState(StrictModel):
    cash: float
    total_value: float
    positions: List[Position] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=utc_now)


class RiskReport(StrictModel):
    approved: bool
    risk_score: float = Field(ge=0, le=100, default=50)
    checks: Dict[str, str] = Field(default_factory=dict)
    reasons: List[str] = Field(default_factory=list)
    risk_mode: RiskMode = RiskMode.NORMAL


class TradeDecision(StrictModel):
    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    cycle_id: str
    symbol: Optional[str] = None
    action: TradeAction
    quantity: int = 0
    price: Optional[float] = None
    reason: str = ""
    risk_report: Optional[RiskReport] = None


class OrderRequest(StrictModel):
    client_order_id: str = Field(default_factory=lambda: str(uuid4()))
    symbol: str
    side: OrderSide
    quantity: int
    order_type: OrderType = OrderType.MARKET
    limit_price: Optional[float] = None
    reason: str = ""


class OrderResult(StrictModel):
    client_order_id: str
    broker_order_id: Optional[str] = None
    symbol: str
    side: OrderSide
    requested_quantity: int
    filled_quantity: int = 0
    avg_fill_price: Optional[float] = None
    status: OrderStatus
    message: str = ""
    timestamp: datetime = Field(default_factory=utc_now)


class TurnoverState(StrictModel):
    target_rub: float = 10_000_000
    current_rub: float = 0.0
    progress: float = Field(ge=0, default=0.0)
    updated_at: datetime = Field(default_factory=utc_now)


class ScoringState(StrictModel):
    portfolio_value: float
    estimated_portfolio_score: float = 0.0
    expert_score_max: float = 30.0
    mode: str = "NORMAL"


class RuleCheckResult(StrictModel):
    compliant: bool
    checks: Dict[str, str] = Field(default_factory=dict)
    violations: List[str] = Field(default_factory=list)


class AgentStatus(StrictModel):
    status: str = "INIT"
    mode: str = "mock"
    stage: CompetitionStage = CompetitionStage.STAGE_1_DEV
    cycle_id: Optional[str] = None
    last_heartbeat: datetime = Field(default_factory=utc_now)
    last_error: Optional[str] = None
    llm_fallback_enabled: bool = True


class LLMResult(StrictModel):
    provider: str
    model: str
    task_type: str
    success: bool
    content: str = ""
    fallback_used: bool = False
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class MemoryUpdate(StrictModel):
    update_id: str = Field(default_factory=lambda: str(uuid4()))
    cycle_id: str
    change_type: str
    target: str
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    reason: str = ""
    rollbackable: bool = True


class PortfolioAction(StrictModel):
    symbol: str
    action: TradeAction
    target_quantity: int = 0
    quantity_delta: int = 0
    estimated_price: float = 0.0
    estimated_value: float = 0.0
    reason: str = ""


class PortfolioPlan(StrictModel):
    cycle_id: str
    actions: List[PortfolioAction] = Field(default_factory=list)
    selected_symbol: Optional[str] = None
    risk_mode: RiskMode = RiskMode.NORMAL
    target_cash_fraction: float = Field(ge=0, le=1, default=0.15)
    projected_cash: Optional[float] = None
    notes: List[str] = Field(default_factory=list)


class PortfolioHeat(StrictModel):
    heat_score: float = Field(ge=0, le=100)
    mode: RiskMode = RiskMode.NORMAL
    components: Dict[str, float] = Field(default_factory=dict)
    reasons: List[str] = Field(default_factory=list)


class WhatIfResult(StrictModel):
    approved: bool
    projected_cash: float
    projected_total_exposure: float = Field(ge=0, default=0.0)
    projected_position_weight: float = Field(ge=0, default=0.0)
    projected_positions_count: int = 0
    reasons: List[str] = Field(default_factory=list)


class RiskConstitution(StrictModel):
    profile: str = "Hackathon Balanced-Alpha"
    max_position_size: float = Field(gt=0, le=1, default=0.20)
    max_total_exposure: float = Field(gt=0, le=1, default=0.85)
    max_daily_drawdown: float = Field(gt=0, le=1, default=0.03)
    max_total_drawdown: float = Field(gt=0, le=1, default=0.10)
    min_reward_risk: float = Field(gt=0, default=1.50)
    require_stop_loss: bool = True
    max_orders_per_cycle: int = Field(gt=0, default=3)
    max_trades_per_day: int = Field(gt=0, default=80)
    block_stale_data: bool = True
    block_low_liquidity: bool = True
    block_large_spread_bps: float = Field(gt=0, default=80.0)


class StagePolicy(StrictModel):
    stage: CompetitionStage = CompetitionStage.STAGE_1_DEV
    manual_override_allowed: bool = True
    remote_portfolio_control_allowed: bool = True
    dashboard_read_only: bool = False
    reason: str = ""


class LLMBudgetState(StrictModel):
    budget_limit_rub: float = 6000.0
    spent_rub: float = 0.0
    calls_count: int = 0
    remaining_rub: float = 6000.0
    allow_call: bool = True
    reason: str = ""


class AIModelRecord(StrictModel):
    provider: str
    model: str
    license_name: str = "unknown"
    commercial_use_allowed: bool = False
    task_types: List[str] = Field(default_factory=list)


class RecoveryState(StrictModel):
    last_checkpoint_id: Optional[str] = None
    restored: bool = False
    portfolio_reconciled: bool = False
    warnings: List[str] = Field(default_factory=list)


class DecisionTrace(StrictModel):
    trace_id: str = Field(default_factory=lambda: str(uuid4()))
    cycle_id: str
    timestamp: datetime = Field(default_factory=utc_now)
    market_snapshot: Optional[MarketSnapshot] = None
    top_opportunities: List[Opportunity] = Field(default_factory=list)
    strategy_votes: List[CouncilDecision] = Field(default_factory=list)
    portfolio_state: Optional[PortfolioState] = None
    risk_report: Optional[RiskReport] = None
    trade_decision: Optional[TradeDecision] = None
    order_result: Optional[OrderResult] = None
    turnover_state: Optional[TurnoverState] = None
    scoring_state: Optional[ScoringState] = None
    rule_check: Optional[RuleCheckResult] = None
    agent_status: Optional[AgentStatus] = None
    llm_result: Optional[LLMResult] = None
    memory_updates: List[MemoryUpdate] = Field(default_factory=list)
    config_version: str = "dev"
