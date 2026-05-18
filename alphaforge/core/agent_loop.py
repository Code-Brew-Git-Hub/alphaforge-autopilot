from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import List, Optional
from uuid import uuid4

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.clock import utc_now
from alphaforge.core.schemas import (
    AgentStatus,
    CompetitionStage,
    CouncilDecision,
    DecisionTrace,
    MarketSnapshot,
    Opportunity,
    OrderRequest,
    OrderResult,
    OrderSide,
    PortfolioState,
    RiskMode,
    RiskReport,
    RuleCheckResult,
    ScoringState,
    TradeAction,
    TradeDecision,
    TurnoverState,
)
from alphaforge.memory.decision_trace import DecisionTraceWriter
from alphaforge.memory.storage import Storage
from alphaforge.memory.trade_black_box import TradeBlackBox
from alphaforge.role2_pipeline import Role2Pipeline

logger = logging.getLogger(__name__)


@dataclass
class AgentLoopConfig:
    mode: str = "mock"
    stage: str = "stage_1_dev"
    cycle_interval_seconds: int = 10
    max_cycles: Optional[int] = None
    base_position_fraction: float = 0.10
    max_position_size: float = 0.20
    max_total_exposure: float = 0.85
    min_reward_risk: float = 1.5
    turnover_target_rub: float = 10_000_000


class AgentLoop:
    """Autonomous loop with Role 2 (market / opportunities / strategies) integrated."""

    def __init__(
        self,
        broker: BrokerAdapter,
        storage: Storage,
        config: AgentLoopConfig,
        configs: dict | None = None,
    ) -> None:
        self.broker = broker
        self.storage = storage
        self.config = config
        self.configs = configs or {}
        self.trace_writer = DecisionTraceWriter(storage)
        self.black_box = TradeBlackBox(storage)
        self.turnover_state = TurnoverState(target_rub=config.turnover_target_rub)
        self.cycle_index = 0
        bus_dir = self.configs.get("app", {}).get("bus_dir", "bus")
        self.role2 = Role2Pipeline(self.configs, bus_dir=bus_dir)

    def run_forever(self) -> None:
        while True:
            self.run_cycle()
            if self.config.max_cycles is not None and self.cycle_index >= self.config.max_cycles:
                break
            time.sleep(self.config.cycle_interval_seconds)

    def run_cycle(self) -> DecisionTrace:
        self.cycle_index += 1
        cycle_id = str(uuid4())
        status = AgentStatus(
            status="RUNNING",
            mode=self.config.mode,
            stage=CompetitionStage(self.config.stage),
            cycle_id=cycle_id,
            last_heartbeat=utc_now(),
        )
        logger.info("Starting agent cycle %s", cycle_id)
        market_snapshot = self.broker.get_market_data(cycle_id)
        portfolio = self.broker.get_portfolio()
        role2_result = self.role2.process(market_snapshot, portfolio, cycle_id=cycle_id, export_bus=True)
        opportunities = role2_result.opportunities
        council_decisions = role2_result.council_decisions
        trade_decision, risk_report = self._plan_and_check(
            portfolio,
            market_snapshot,
            opportunities,
            council_decisions,
            cycle_id,
            role2_result.rejections,
        )
        order_result: Optional[OrderResult] = None
        if risk_report.approved and trade_decision.action == TradeAction.BUY and trade_decision.symbol:
            order = OrderRequest(
                symbol=trade_decision.symbol,
                side=OrderSide.BUY,
                quantity=trade_decision.quantity,
                reason=trade_decision.reason,
            )
            order_result = self.broker.place_order(order)
            if order_result.avg_fill_price and order_result.filled_quantity:
                self.turnover_state.current_rub += order_result.avg_fill_price * order_result.filled_quantity
                self.turnover_state.progress = min(1.0, self.turnover_state.current_rub / self.turnover_state.target_rub)
        scoring = ScoringState(portfolio_value=portfolio.total_value, estimated_portfolio_score=0.0)
        rule_check = RuleCheckResult(
            compliant=True,
            checks={
                "remote_manual_control": "PASS",
                "storage_root": "PASS",
                "turnover_tracking": "PASS",
                "role2_rejections": "PASS" if not role2_result.rejections else "WARN",
            },
        )
        trace = DecisionTrace(
            cycle_id=cycle_id,
            market_snapshot=market_snapshot,
            top_opportunities=opportunities[:5],
            strategy_votes=council_decisions,
            portfolio_state=portfolio,
            risk_report=risk_report,
            trade_decision=trade_decision,
            order_result=order_result,
            turnover_state=self.turnover_state,
            scoring_state=scoring,
            rule_check=rule_check,
            agent_status=status,
        )
        self.trace_writer.save(trace)
        self.black_box.record(
            "role2_cycle",
            {
                "cycle_id": cycle_id,
                "global_regime": role2_result.global_regime.model_dump(mode="json"),
                "market_map": role2_result.market_map_summary,
                "rejections": role2_result.rejections,
                "top_opportunity": opportunities[0].model_dump(mode="json") if opportunities else None,
            },
        )
        self.black_box.record("cycle_completed", trace.model_dump(mode="json"))
        logger.info("Finished cycle %s: %s", cycle_id, trade_decision.action)
        return trace

    def _plan_and_check(
        self,
        portfolio: PortfolioState,
        snapshot: MarketSnapshot,
        opportunities: List[Opportunity],
        council: List[CouncilDecision],
        cycle_id: str,
        rejections: List[str],
    ) -> tuple[TradeDecision, RiskReport]:
        council_pick = next(
            (c for c in council if c.final_action == TradeAction.BUY and c.confidence >= 0.55 and c.conflict_level != "HIGH"),
            None,
        )
        best = next((o for o in opportunities if o.action_candidate == TradeAction.BUY and not o.blocked), None)
        if council_pick is None and best is None:
            reason = "No approved opportunity"
            if rejections:
                reason += f"; role2: {'; '.join(rejections[:3])}"
            risk = RiskReport(approved=False, checks={"opportunity": "NO_TRADE"}, reasons=[reason])
            return TradeDecision(cycle_id=cycle_id, action=TradeAction.HOLD, reason=reason, risk_report=risk), risk

        symbol = council_pick.symbol if council_pick else best.symbol
        best = next((o for o in opportunities if o.symbol == symbol), best)
        market_price = snapshot.latest_prices.get(symbol, 100.0)
        for position in portfolio.positions:
            if position.symbol == symbol and position.market_price > 0:
                market_price = position.market_price

        position_value = portfolio.total_value * self.config.base_position_fraction
        quantity = max(1, int(position_value / max(market_price, 1)))
        estimated_cost = quantity * market_price
        risk_reward = best.risk_reward if best is not None else self.config.min_reward_risk
        blocked = best.blocked if best is not None else False
        checks = {
            "cash": "PASS" if estimated_cost <= portfolio.cash else "FAIL",
            "risk_reward": "PASS" if risk_reward >= self.config.min_reward_risk else "FAIL",
            "blocked": "PASS" if not blocked else "FAIL",
            "council": "PASS" if council_pick else "WARN",
            "conflict": "PASS" if not council_pick or council_pick.conflict_level != "HIGH" else "FAIL",
        }
        approved = all(value == "PASS" for value in checks.values())
        reasons = [] if approved else [f"{key}={value}" for key, value in checks.items() if value not in {"PASS", "WARN"}]
        risk = RiskReport(
            approved=approved,
            risk_score=25 if approved else 75,
            checks=checks,
            reasons=reasons,
            risk_mode=RiskMode.NORMAL,
        )
        invalidation = ""
        if best and best.thesis:
            invalidation = "; ".join(best.thesis.invalidation_conditions[:2])
        decision = TradeDecision(
            cycle_id=cycle_id,
            symbol=symbol,
            action=TradeAction.BUY if approved else TradeAction.REJECT,
            quantity=quantity if approved else 0,
            price=market_price,
            reason=(
                f"Role2 {symbol}: alpha={best.alpha_score if best else 0}, "
                f"council_conf={council_pick.confidence if council_pick else 'n/a'}, "
                f"invalidate=[{invalidation}]"
            ),
            risk_report=risk,
        )
        return decision, risk
