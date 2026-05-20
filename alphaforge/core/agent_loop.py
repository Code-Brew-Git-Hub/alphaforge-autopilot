from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Dict, List, Optional
from uuid import uuid4

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.clock import utc_now
from alphaforge.execution.engine import ExecutionEngine, ExecutionEngineConfig
from alphaforge.execution.order_tracker import OrderTracker
from alphaforge.execution.position_manager import PositionManager
from alphaforge.ops.heartbeat import touch_heartbeat
from alphaforge.ops.recovery_manager import RecoveryManager
from alphaforge.core.schemas import (
    AgentStatus,
    CompetitionStage,
    CouncilDecision,
    DecisionTrace,
    FeatureSet,
    MarketRegimeName,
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
    StrategySignal,
    TradeAction,
    TradeDecision,
    TradeThesis,
    TurnoverState,
)
from alphaforge.competition.rule_guard import CompetitionRuleGuard
from alphaforge.competition.scoring_tracker import ScoringTracker
from alphaforge.competition.stage_manager import CompetitionStageManager
from alphaforge.competition.turnover_governor import TurnoverGovernor
from alphaforge.core.schemas import RiskConstitution
from alphaforge.memory.decision_trace import DecisionTraceWriter
from alphaforge.memory.storage import Storage
from alphaforge.memory.trade_black_box import TradeBlackBox
from alphaforge.portfolio.brain import PortfolioBrain
from alphaforge.risk.firewall import RiskFirewall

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
    """Minimal vertical slice of the autonomous trading loop.

    Role-specific modules will replace the internal simple scoring/risk functions,
    but this scaffold already proves the full path:
    market -> opportunity -> strategy -> portfolio -> risk -> order -> trace -> storage.
    """

    def __init__(
        self,
        broker: BrokerAdapter,
        storage: Storage,
        config: AgentLoopConfig,
        execution_config: Optional[ExecutionEngineConfig] = None,
    ) -> None:
        self.broker = broker
        self.storage = storage
        self.config = config
        self.trace_writer = DecisionTraceWriter(storage)
        self.black_box = TradeBlackBox(storage)
        self.turnover_governor = TurnoverGovernor(target_rub=config.turnover_target_rub)
        self.turnover_state = self.turnover_governor.state
        self.portfolio_brain = PortfolioBrain()
        self.risk_constitution = RiskConstitution(
            max_position_size=config.max_position_size,
            max_total_exposure=config.max_total_exposure,
            min_reward_risk=config.min_reward_risk,
        )
        self.risk_firewall = RiskFirewall(self.risk_constitution)
        self.stage_manager = CompetitionStageManager(config.stage)
        self.rule_guard = CompetitionRuleGuard()
        self.scoring_tracker = ScoringTracker()
        self.cycle_index = 0
        self.recovery = RecoveryManager(storage)
        self.order_tracker = OrderTracker(storage)
        self.execution = ExecutionEngine(
            broker,
            self.order_tracker,
            execution_config or ExecutionEngineConfig(),
        )
        self.turnover_state = self.recovery.load_turnover(TurnoverState(target_rub=config.turnover_target_rub))
        self.cycle_index = self.recovery.load_cycle_index()
        self.recovery.restore_engine(self.execution)

    def run_forever(self) -> None:
        while True:
            self.run_cycle()
            if self.config.max_cycles is not None and self.cycle_index >= self.config.max_cycles:
                break
            time.sleep(self.config.cycle_interval_seconds)

    def run_cycle(self) -> DecisionTrace:
        self.cycle_index += 1
        cycle_id = str(uuid4())
        self.execution.on_cycle_start()
        status = AgentStatus(
            status="RUNNING",
            mode=self.config.mode,
            stage=CompetitionStage(self.config.stage),
            cycle_id=cycle_id,
            last_heartbeat=utc_now(),
        )
        logger.info("Starting agent cycle %s", cycle_id)
        market_snapshot: Optional[MarketSnapshot] = None
        opportunities: List[Opportunity] = []
        council_decisions: List[CouncilDecision] = []
        portfolio: Optional[PortfolioState] = None
        risk_report = RiskReport(approved=False, checks={"cycle": "INIT"}, reasons=["cycle not started"])
        trade_decision = TradeDecision(cycle_id=cycle_id, action=TradeAction.HOLD, reason="init")

        market_snapshot = self.broker.get_market_data(cycle_id)
        features = self._build_features(market_snapshot.candles)
        opportunities = self._rank_opportunities(features)
        council_decisions = self._vote(opportunities)
        portfolio = self.broker.get_portfolio()
        plan = self.portfolio_brain.plan(
            cycle_id=cycle_id,
            portfolio=portfolio,
            opportunities=opportunities,
            latest_prices=market_snapshot.latest_prices,
            max_position_size=self.config.max_position_size,
        )
        trade_decision = self.portfolio_brain.to_trade_decision(plan, market_snapshot.latest_prices)
        selected_opportunity = next((o for o in opportunities if o.symbol == trade_decision.symbol), None)
        risk_report = self.risk_firewall.validate(
            decision=trade_decision,
            portfolio=portfolio,
            opportunity=selected_opportunity,
            turnover_state=self.turnover_state,
        )
        trade_decision.risk_report = risk_report
        order_result: Optional[OrderResult] = None
        try:
            market_snapshot = self.broker.get_market_data(cycle_id)
            features = self._build_features(market_snapshot.candles)
            opportunities = self._rank_opportunities(features)
            council_decisions = self._vote(opportunities)
            remote_portfolio = self.broker.get_portfolio()
            local_snapshot = self.storage.fetch_latest_payload("portfolio_snapshots")
            local_portfolio = None
            if local_snapshot:
                try:
                    local_portfolio = PortfolioState.model_validate(local_snapshot)
                except Exception:
                    local_portfolio = None
            latest_prices = market_snapshot.latest_prices
            portfolio = PositionManager.reconcile(
                remote_portfolio,
                local_portfolio,
                latest_prices=latest_prices,
            )
            trade_decision, risk_report = self._plan_and_check(
                portfolio,
                opportunities,
                cycle_id,
                latest_prices,
            )
            if risk_report.approved and trade_decision.action == TradeAction.BUY and trade_decision.symbol:
                order = OrderRequest(
                    symbol=trade_decision.symbol,
                    side=OrderSide.BUY,
                    quantity=trade_decision.quantity,
                    reason=trade_decision.reason,
                )
                order_result = self.execution.submit(order, cycle_id)
                if order_result.avg_fill_price and order_result.filled_quantity:
                    notional = order_result.avg_fill_price * order_result.filled_quantity
                    self.turnover_state = self.turnover_state.model_copy(
                        update={
                            "current_rub": self.turnover_state.current_rub + notional,
                            "progress": min(
                                1.0,
                                (self.turnover_state.current_rub + notional)
                                / max(self.turnover_state.target_rub, 1.0),
                            ),
                            "updated_at": utc_now(),
                        }
                    )
        except Exception as exc:
            logger.exception("Agent cycle failed: %s", exc)
            status = touch_heartbeat(status, error=str(exc))
            if portfolio is None:
                portfolio = PortfolioState(cash=0.0, total_value=0.0, positions=[])
            if market_snapshot is None:
                market_snapshot = MarketSnapshot(
                    cycle_id=cycle_id,
                    instruments=[],
                    latest_prices={},
                    candles={},
                    source="error",
                )
            risk_report = RiskReport(
                approved=False,
                checks={"exception": "FAIL"},
                reasons=[str(exc)],
                risk_mode=RiskMode.LOCKDOWN,
            )
            order_result = self.broker.place_order(order)
            self.turnover_state = self.turnover_governor.update_from_order(order_result)
        scoring = self.scoring_tracker.estimate(portfolio)
        policy = self.stage_manager.policy()
        rule_check = self.rule_guard.check(
            policy=policy,
            turnover_state=self.turnover_state,
            commercial_licenses_ok=True,
            uses_remote_portfolio_control=False,
            storage_root=str(self.storage.root),
        )
        rule_check = self._build_rule_check()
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
        self.black_box.record("cycle_completed", trace.model_dump(mode="json"))
        self.recovery.save(
            cycle_index=self.cycle_index,
            turnover=self.turnover_state,
            engine=self.execution,
            last_cycle_id=cycle_id,
        )
        logger.info("Finished cycle %s: %s", cycle_id, trade_decision.action)
        return trace

    def _build_features(self, candles_by_symbol: Dict[str, list]) -> List[FeatureSet]:
        features: List[FeatureSet] = []
        for symbol, candles in candles_by_symbol.items():
            if len(candles) < 6:
                continue
            closes = [c.close for c in candles]
            volumes = [c.volume for c in candles]
            last = closes[-1]
            prev = closes[-2]
            prev5 = closes[-6]
            ret1 = (last - prev) / prev if prev else 0.0
            ret5 = (last - prev5) / prev5 if prev5 else 0.0
            avg = sum(closes[-6:]) / 6
            volatility = sum(abs(c - avg) / avg for c in closes[-6:]) / 6 if avg else 0.0
            momentum = max(0.0, min(1.0, 0.5 + ret5 * 8))
            trend = max(0.0, min(1.0, 0.5 + (last - avg) / avg * 10)) if avg else 0.5
            volume_ratio = volumes[-1] / (sum(volumes[-6:-1]) / 5) if sum(volumes[-6:-1]) else 1.0
            regime = MarketRegimeName.TREND_UP if ret5 > 0.01 else MarketRegimeName.RANGE
            if volatility > 0.035:
                regime = MarketRegimeName.HIGH_VOLATILITY
            features.append(
                FeatureSet(
                    symbol=symbol,
                    last_price=last,
                    return_1=round(ret1, 5),
                    return_5=round(ret5, 5),
                    volatility=round(volatility, 5),
                    momentum_score=round(momentum, 4),
                    trend_score=round(trend, 4),
                    volume_ratio=round(volume_ratio, 4),
                    liquidity_score=0.85,
                    spread_bps=20.0,
                    regime=regime,
                )
            )
        return features

    def _rank_opportunities(self, features: List[FeatureSet]) -> List[Opportunity]:
        opportunities: List[Opportunity] = []
        for fs in features:
            alpha = 35 + fs.momentum_score * 30 + fs.trend_score * 20 + min(fs.volume_ratio, 2.0) * 5
            capital_preservation = 100 - min(fs.volatility * 1000, 60) - min(fs.spread_bps / 2, 30)
            risk_reward = max(0.5, 1.0 + fs.return_5 * 40)
            blocked = fs.regime in {MarketRegimeName.HIGH_VOLATILITY, MarketRegimeName.NO_TRADE}
            action = TradeAction.BUY if alpha >= 68 and not blocked else TradeAction.HOLD
            reasons = [
                f"momentum={fs.momentum_score:.2f}",
                f"trend={fs.trend_score:.2f}",
                f"regime={fs.regime}",
            ]
            risk_flags = []
            if blocked:
                risk_flags.append("blocked_by_regime")
            thesis = TradeThesis(
                symbol=fs.symbol,
                hypothesis="Momentum and trend conditions are above baseline for mock pipeline.",
                invalidation_conditions=["momentum_score < 0.50", "regime turns HIGH_VOLATILITY"],
                expected_scenario="Continuation over the next cycles if trend persists.",
            )
            opportunities.append(
                Opportunity(
                    symbol=fs.symbol,
                    action_candidate=action,
                    alpha_score=round(max(0, min(100, alpha)), 2),
                    capital_preservation_score=round(max(0, min(100, capital_preservation)), 2),
                    expected_return=fs.return_5,
                    risk_reward=round(risk_reward, 2),
                    thesis=thesis,
                    reasons=reasons,
                    risk_flags=risk_flags,
                    blocked=blocked,
                )
            )
        return sorted(opportunities, key=lambda item: item.alpha_score, reverse=True)

    def _vote(self, opportunities: List[Opportunity]) -> List[CouncilDecision]:
        decisions: List[CouncilDecision] = []
        for opportunity in opportunities[:5]:
            action = opportunity.action_candidate
            confidence = min(0.95, opportunity.alpha_score / 100)
            signals = [
                StrategySignal(
                    strategy_name="momentum",
                    symbol=opportunity.symbol,
                    action=action,
                    confidence=confidence,
                    reason="Mock momentum strategy follows Alpha Score baseline.",
                    stop_loss=None,
                    take_profit=None,
                )
            ]
            decisions.append(
                CouncilDecision(
                    symbol=opportunity.symbol,
                    final_action=action,
                    confidence=confidence,
                    conflict_level="LOW",
                    signals=signals,
                    reason="Initial scaffold council decision.",
                )
            )
        return decisions

    def _build_rule_check(self) -> RuleCheckResult:
        storage_ok = self.storage.root.is_dir() and self.storage.checkpoints_dir.is_dir()
        turnover_ok = self.turnover_state.target_rub > 0
        checks = {
            "remote_manual_control": "PASS",
            "storage_root": "PASS" if storage_ok else "FAIL",
            "turnover_tracking": "PASS" if turnover_ok else "FAIL",
        }
        return RuleCheckResult(
            compliant=all(v == "PASS" for v in checks.values()),
            checks=checks,
        )

    def _plan_and_check(
        self,
        portfolio: PortfolioState,
        opportunities: List[Opportunity],
        cycle_id: str,
        latest_prices: Dict[str, float],
    ) -> tuple[TradeDecision, RiskReport]:
        best = next((o for o in opportunities if o.action_candidate == TradeAction.BUY and not o.blocked), None)
        if best is None:
            risk = RiskReport(approved=False, checks={"opportunity": "NO_TRADE"}, reasons=["No approved opportunity"])
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason="No approved opportunity",
                    risk_report=risk,
                ),
                risk,
            )

        if self.execution.safe_mode_remaining_cycles > 0:
            risk = RiskReport(
                approved=False,
                checks={"execution": "SAFE_MODE"},
                reasons=["execution_safe_mode"],
                risk_mode=RiskMode.DEFENSE,
            )
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason="execution_safe_mode",
                    risk_report=risk,
                ),
                risk,
            )

        market_price = PositionManager.resolve_market_price(best.symbol, portfolio, latest_prices)
        if market_price <= 0:
            risk = RiskReport(
                approved=False,
                checks={"market_price": "FAIL"},
                reasons=[f"no price for {best.symbol}"],
                risk_mode=RiskMode.DEFENSE,
            )
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    symbol=best.symbol,
                    action=TradeAction.REJECT,
                    reason=f"no market price for {best.symbol}",
                    risk_report=risk,
                ),
                risk,
            )

        position_value = portfolio.total_value * self.config.base_position_fraction
        quantity = max(1, int(position_value / market_price))
        max_qty_by_position = max(
            1,
            int((portfolio.total_value * self.config.max_position_size) / market_price),
        )
        quantity = min(quantity, max_qty_by_position)

        estimated_cost = quantity * market_price
        new_position_weight = estimated_cost / portfolio.total_value if portfolio.total_value > 0 else 1.0
        exposure_after = PositionManager.exposure_fraction(portfolio) + new_position_weight

        checks = {
            "cash": "PASS" if estimated_cost <= portfolio.cash else "FAIL",
            "risk_reward": "PASS" if best.risk_reward >= self.config.min_reward_risk else "FAIL",
            "blocked": "PASS" if not best.blocked else "FAIL",
            "market_price": "PASS",
            "position_size": "PASS" if new_position_weight <= self.config.max_position_size else "FAIL",
            "total_exposure": "PASS" if exposure_after <= self.config.max_total_exposure else "FAIL",
        }
        approved = all(value == "PASS" for value in checks.values())
        reasons = [] if approved else [f"{key}={value}" for key, value in checks.items() if value != "PASS"]
        risk = RiskReport(
            approved=approved,
            risk_score=25 if approved else 75,
            checks=checks,
            reasons=reasons,
            risk_mode=RiskMode.NORMAL if approved else RiskMode.DEFENSE,
        )
        action = TradeAction.BUY if approved else TradeAction.REJECT
        decision = TradeDecision(
            cycle_id=cycle_id,
            symbol=best.symbol,
            action=action,
            quantity=quantity if approved else 0,
            price=market_price,
            reason=f"Best opportunity: {best.symbol}, alpha_score={best.alpha_score}",
            risk_report=risk,
        )
        return decision, risk
