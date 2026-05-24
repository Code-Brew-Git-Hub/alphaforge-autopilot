from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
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
    LLMResult,
    FeatureSet,
    MarketRegimeName,
    MarketSnapshot,
    Opportunity,
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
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
from alphaforge.competition.scoring_tracker import ScoringTracker
from alphaforge.competition.stage_manager import CompetitionStageManager
from alphaforge.competition.turnover_governor import TurnoverGovernor
from alphaforge.competition.wash_trade_tracker import WashTradeTracker
from alphaforge.compliance.rule_compliance import RuleComplianceService
from alphaforge.core.schemas import RiskConstitution
from alphaforge.memory.decision_trace import DecisionTraceWriter
from alphaforge.memory.storage import Storage
from alphaforge.memory.trade_black_box import TradeBlackBox
from alphaforge.ai.analyst import AIAnalyst
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.ai.settings import build_llm_router, resolve_ai_settings
from alphaforge.ai.trading_advisor import LLMTradingAdvisor
from alphaforge.compliance.ai_audit_log import AIAuditLog
from alphaforge.portfolio.brain import PortfolioBrain
from alphaforge.portfolio.drawdown_tracker import DrawdownTracker
from alphaforge.market.algopack_feed import fetch_algopack_for_symbols
from alphaforge.role2_pipeline import Role2Pipeline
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
        configs: Dict[str, Dict[str, Any]] | None = None,
        execution_config: Optional[ExecutionEngineConfig] = None,
        llm_router: Optional[LLMProviderRouter] = None,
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
        self.rule_compliance = RuleComplianceService()
        self.scoring_tracker = ScoringTracker()
        self.cycle_index = 0
        self.recovery = RecoveryManager(storage)
        self.drawdown_tracker = self.recovery.load_drawdown()
        self.wash_tracker = self.recovery.load_wash_tracker()
        self._daily_drawdown = 0.0
        self._total_drawdown = 0.0
        self.order_tracker = OrderTracker(storage)
        self.execution = ExecutionEngine(
            broker,
            self.order_tracker,
            execution_config or ExecutionEngineConfig(),
        )
        self.turnover_state = self.recovery.load_turnover(TurnoverState(target_rub=config.turnover_target_rub))
        self.turnover_governor.state = self.turnover_state
        self.cycle_index = self.recovery.load_cycle_index()
        self.recovery.restore_engine(self.execution)
        configs = configs or {}
        ai_settings = resolve_ai_settings(configs)
        self.llm_controls_trading = ai_settings.controls_trading
        self.llm_router = llm_router or build_llm_router(settings=ai_settings, configs=configs)
        self.trading_advisor = LLMTradingAdvisor(self.llm_router)
        self.ai_analyst = AIAnalyst(router=self.llm_router)
        self.ai_audit = AIAuditLog(storage)
        bus_dir = str(storage.root / "bus")
        self.role2_pipeline = Role2Pipeline(configs, bus_dir=bus_dir) if configs.get("universe") else None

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
        self.turnover_governor.state = self.turnover_state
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
        order_result: Optional[OrderResult] = None
        trading_llm: Optional[LLMResult] = None

        try:
            market_snapshot = self.broker.get_market_data(cycle_id)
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
            self._daily_drawdown, self._total_drawdown = self.drawdown_tracker.update(
                portfolio.total_value,
                as_of=utc_now(),
            )
            opportunities, council_decisions = self._run_role2_analysis(
                market_snapshot,
                portfolio,
                cycle_id,
            )
            trade_decision, risk_report, trading_llm = self._decide_trade(
                cycle_id=cycle_id,
                portfolio=portfolio,
                opportunities=opportunities,
                council_decisions=council_decisions,
                latest_prices=latest_prices,
            )
            if risk_report.approved and trade_decision.symbol and trade_decision.quantity > 0:
                if trade_decision.action in {TradeAction.BUY, TradeAction.ADD}:
                    side = OrderSide.BUY
                elif trade_decision.action in {TradeAction.SELL, TradeAction.REDUCE, TradeAction.CLOSE}:
                    side = OrderSide.SELL
                else:
                    side = None
                if side is not None:
                    order = OrderRequest(
                        symbol=trade_decision.symbol,
                        side=side,
                        quantity=trade_decision.quantity,
                        reason=trade_decision.reason,
                    )
                    order_result = self.execution.submit(order, cycle_id)
                    self._apply_fill_to_turnover(order_result)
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
            trade_decision = TradeDecision(
                cycle_id=cycle_id,
                action=TradeAction.HOLD,
                reason=f"cycle_exception: {exc}",
                risk_report=risk_report,
            )
            order_result = None

        scoring = self.scoring_tracker.estimate(portfolio)
        policy = self.stage_manager.policy()
        rule_check = self.rule_compliance.check_all(
            policy=policy,
            turnover=self.turnover_state,
            storage_root=str(self.storage.root),
            uses_remote_portfolio_control=False,
        )
        rule_check = self._merge_rule_check(rule_check)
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
            llm_result=trading_llm,
        )
        trace = self._attach_llm_explanation(trace)
        self.trace_writer.save(trace)
        self.black_box.record("cycle_completed", trace.model_dump(mode="json"))
        self.recovery.save(
            cycle_index=self.cycle_index,
            turnover=self.turnover_state,
            engine=self.execution,
            last_cycle_id=cycle_id,
            drawdown=self.drawdown_tracker,
            wash_tracker=self.wash_tracker,
        )
        logger.info("Finished cycle %s: %s", cycle_id, trade_decision.action)
        return trace

    def _attach_llm_explanation(self, trace: DecisionTrace) -> DecisionTrace:
        if trace.llm_result is not None or not self.llm_router.enabled:
            return trace
        if self.llm_controls_trading:
            return trace
        try:
            llm_result = self.ai_analyst.explain_decision(trace)
            self.ai_audit.record(llm_result, prompt_summary="decision_explanation")
            return trace.model_copy(update={"llm_result": llm_result})
        except Exception as exc:  # noqa: BLE001 - LLM must not break trading loop.
            logger.warning("LLM explanation failed: %s", exc)
            return trace

    @classmethod
    def build_llm_router_from_configs(cls, configs: dict) -> LLMProviderRouter:
        return build_llm_router(configs=configs)

    def _apply_fill_to_turnover(self, order_result: OrderResult) -> None:
        if order_result.status not in {OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED}:
            return
        if not order_result.avg_fill_price or not order_result.filled_quantity:
            return
        self.turnover_governor.state = self.turnover_state
        self.turnover_state = self.turnover_governor.update_from_order(order_result)
        self.wash_tracker.record(order_result)

    def _merge_rule_check(self, base: RuleCheckResult) -> RuleCheckResult:
        storage_ok = self.storage.root.is_dir() and self.storage.checkpoints_dir.is_dir()
        checks = dict(base.checks)
        checks["storage_layout"] = "PASS" if storage_ok else "FAIL"
        round_trips, avg_hold = self.wash_tracker.round_trip_stats()
        wash_warn, wash_msg = self.turnover_governor.artificial_turnover_warning(round_trips, avg_hold)
        checks["artificial_turnover"] = "WARN" if wash_warn else "PASS"
        violations = list(base.violations)
        if not storage_ok:
            violations.append("storage directories missing")
        if wash_warn:
            checks["artificial_turnover_detail"] = wash_msg
        compliant = base.compliant and storage_ok
        return RuleCheckResult(compliant=compliant, checks=checks, violations=violations)

    def _allowed_symbols(
        self,
        opportunities: List[Opportunity],
        latest_prices: Dict[str, float],
    ) -> List[str]:
        if self.role2_pipeline is not None:
            return sorted(self.role2_pipeline._scanner.allowed_symbols)
        symbols = {o.symbol for o in opportunities}
        symbols.update(latest_prices.keys())
        return sorted(symbols)

    @staticmethod
    def _algopack_symbols(
        opportunities: List[Opportunity],
        portfolio: PortfolioState,
        *,
        max_symbols: int = 12,
    ) -> List[str]:
        symbols: set[str] = set()
        for opp in opportunities[:8]:
            if opp.symbol:
                symbols.add(opp.symbol)
        for pos in portfolio.positions:
            if pos.symbol:
                symbols.add(pos.symbol)
        return sorted(symbols)[:max_symbols]

    def _decide_trade(
        self,
        *,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: List[Opportunity],
        council_decisions: List[CouncilDecision],
        latest_prices: Dict[str, float],
    ) -> tuple[TradeDecision, RiskReport, Optional[LLMResult]]:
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
                None,
            )

        heat = self.portfolio_brain.heat_meter.calculate(portfolio, daily_drawdown=self._daily_drawdown)
        hint_mode, _ = self.turnover_governor.mode_hint(
            days_left=self.stage_manager.days_left(),
            portfolio_heat=heat.heat_score,
            daily_drawdown=self._daily_drawdown,
        )
        effective_risk = heat.mode
        if heat.mode not in {RiskMode.LOCKDOWN, RiskMode.DEFENSE} and hint_mode == RiskMode.OPPORTUNITY:
            effective_risk = RiskMode.OPPORTUNITY

        plan = self.portfolio_brain.plan(
            cycle_id=cycle_id,
            portfolio=portfolio,
            opportunities=opportunities,
            latest_prices=latest_prices,
            max_position_size=self.config.max_position_size,
            risk_mode=effective_risk,
        )
        buy_hint = self.portfolio_brain.to_trade_decision(plan, latest_prices)
        algorithm_hint = {
            "risk_mode": str(effective_risk),
            "selected_symbol": plan.selected_symbol,
            "notes": plan.notes[:6],
            "portfolio_brain_buy": (
                {
                    "symbol": buy_hint.symbol,
                    "action": str(buy_hint.action),
                    "quantity": buy_hint.quantity,
                    "reason": buy_hint.reason,
                }
                if buy_hint.action in {TradeAction.BUY, TradeAction.ADD} and buy_hint.symbol
                else None
            ),
            "reduce_symbols": [
                a.symbol for a in plan.actions if a.quantity_delta < 0 and a.action in {TradeAction.REDUCE, TradeAction.SELL, TradeAction.CLOSE}
            ],
        }

        if self.llm_router.enabled and self.llm_controls_trading:
            algopack_symbols = self._algopack_symbols(opportunities, portfolio)
            algopack_metrics = fetch_algopack_for_symbols(algopack_symbols)
            llm_decision, llm_result = self.trading_advisor.decide(
                cycle_id=cycle_id,
                portfolio=portfolio,
                opportunities=opportunities,
                council_decisions=council_decisions,
                latest_prices=latest_prices,
                allowed_symbols=self._allowed_symbols(opportunities, latest_prices),
                risk_mode=effective_risk,
                daily_drawdown=self._daily_drawdown,
                portfolio_heat=heat.heat_score,
                turnover_state=self.turnover_state,
                algorithm_hint=algorithm_hint,
                algopack_by_symbol=algopack_metrics,
            )
            self.ai_audit.record(llm_result, prompt_summary="trading_decision")
            if llm_decision is not None:
                if llm_decision.action in {TradeAction.HOLD, TradeAction.REJECT}:
                    risk = RiskReport(
                        approved=False,
                        checks={"llm": "HOLD"},
                        reasons=[llm_decision.reason or "LLM hold"],
                        risk_mode=effective_risk,
                    )
                    llm_decision = llm_decision.model_copy(update={"risk_report": risk})
                    return llm_decision, risk, llm_result
                selected_opp = next((o for o in opportunities if o.symbol == llm_decision.symbol), None)
                risk = self.risk_firewall.validate(
                    decision=llm_decision,
                    portfolio=portfolio,
                    opportunity=selected_opp,
                    daily_drawdown=self._daily_drawdown,
                    turnover_state=self.turnover_state,
                )
                llm_decision = llm_decision.model_copy(update={"risk_report": risk})
                if not risk.approved:
                    veto = TradeDecision(
                        cycle_id=cycle_id,
                        action=TradeAction.HOLD,
                        symbol=llm_decision.symbol,
                        reason=f"Risk veto after LLM: {'; '.join(risk.reasons)}",
                        risk_report=risk,
                    )
                    return veto, risk, llm_result
                return llm_decision, risk, llm_result
            reason = llm_result.error or (llm_result.metadata or {}).get("reason") or "invalid or empty LLM response"
            logger.warning(
                "LLM trading decision unavailable, using algorithmic fallback: %s (provider=%s fallback_used=%s)",
                reason,
                llm_result.provider,
                llm_result.fallback_used,
            )

        return (*self._decide_trade_algorithmic(
            cycle_id=cycle_id,
            portfolio=portfolio,
            opportunities=opportunities,
            latest_prices=latest_prices,
            plan=plan,
            effective_risk=effective_risk,
        ), None)

    def _decide_trade_algorithmic(
        self,
        *,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: List[Opportunity],
        latest_prices: Dict[str, float],
        plan,
        effective_risk: RiskMode,
    ) -> tuple[TradeDecision, RiskReport]:
        for action in plan.actions:
            if action.action not in {TradeAction.REDUCE, TradeAction.SELL, TradeAction.CLOSE}:
                continue
            if action.quantity_delta >= 0:
                continue
            qty = abs(int(action.quantity_delta))
            if qty <= 0:
                continue
            price = float(latest_prices.get(action.symbol) or action.estimated_price or 0.0)
            if price <= 0:
                price = PositionManager.resolve_market_price(action.symbol, portfolio, latest_prices)
            if price <= 0:
                continue
            td = TradeDecision(
                cycle_id=cycle_id,
                symbol=action.symbol,
                action=action.action,
                quantity=qty,
                price=price or None,
                reason=action.reason or "portfolio rebalancing reduce",
            )
            opp = next((o for o in opportunities if o.symbol == action.symbol), None)
            risk = self.risk_firewall.validate(
                decision=td,
                portfolio=portfolio,
                opportunity=opp,
                daily_drawdown=self._daily_drawdown,
                turnover_state=self.turnover_state,
            )
            td.risk_report = risk
            return td, risk

        buy_td = self.portfolio_brain.to_trade_decision(plan, latest_prices)
        if buy_td.action in {TradeAction.BUY, TradeAction.ADD} and buy_td.symbol and buy_td.quantity > 0:
            selected_opp = next((o for o in opportunities if o.symbol == buy_td.symbol), None)
            risk = self.risk_firewall.validate(
                decision=buy_td,
                portfolio=portfolio,
                opportunity=selected_opp,
                daily_drawdown=self._daily_drawdown,
                turnover_state=self.turnover_state,
            )
            buy_td.risk_report = risk
            return buy_td, risk

        return self._plan_and_check(portfolio, opportunities, cycle_id, latest_prices)

    def _run_role2_analysis(
        self,
        market_snapshot: MarketSnapshot,
        portfolio: PortfolioState,
        cycle_id: str,
    ) -> tuple[List[Opportunity], List[CouncilDecision]]:
        if self.role2_pipeline is not None:
            try:
                result = self.role2_pipeline.process(
                    market_snapshot,
                    portfolio,
                    cycle_id=cycle_id,
                    export_bus=True,
                )
                return result.opportunities, result.council_decisions
            except Exception as exc:
                logger.warning("Role2 pipeline failed, using legacy scoring: %s", exc)
        features = self._build_features(market_snapshot.candles)
        opportunities = self._rank_opportunities(features)
        return opportunities, self._vote(opportunities)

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
