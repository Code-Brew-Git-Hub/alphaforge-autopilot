from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional
from uuid import uuid4

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.agent_config import AgentLoopConfig
from alphaforge.core.clock import utc_now
from alphaforge.core.legacy_market_analysis import run_legacy_analysis
from alphaforge.core.trade_decision_engine import TradeDecisionEngine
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
    TradeAction,
    TradeDecision,
    TurnoverState,
)
from alphaforge.competition.scoring_tracker import ScoringTracker
from alphaforge.competition.stage_manager import CompetitionStageManager
from alphaforge.competition.turnover_governor import TurnoverGovernor
from alphaforge.competition.wash_trade_tracker import WashTradeTracker
from alphaforge.compliance.rule_compliance import RuleComplianceService
from alphaforge.memory.decision_trace import DecisionTraceWriter
from alphaforge.memory.storage import Storage
from alphaforge.memory.trade_black_box import TradeBlackBox
from alphaforge.ai.analyst import AIAnalyst
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.ai.settings import build_llm_router, resolve_ai_settings
from alphaforge.ai.trading_advisor import LLMTradingAdvisor
from alphaforge.compliance.ai_audit_log import AIAuditLog
from alphaforge.memory.adaptive_memory import AdaptiveTradingMemory
from alphaforge.portfolio.brain import PortfolioBrain
from alphaforge.market.external_candles import enrich_snapshot_with_iss_candles
from alphaforge.market_analysis_pipeline import MarketAnalysisPipeline
from alphaforge.risk.constitution import RiskConstitutionLoader
from alphaforge.risk.firewall import RiskFirewall
from alphaforge.risk.trading_guards import TradingGuards
from alphaforge.core.schemas import Instrument

logger = logging.getLogger(__name__)

__all__ = ["AgentLoop", "AgentLoopConfig"]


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
        portfolio_cfg = (configs or {}).get("portfolio", {})
        risk_cfg = (configs or {}).get("risk_constitution", {})
        self.risk_constitution = RiskConstitutionLoader.from_dict(
            {
                **risk_cfg,
                "max_position_size": config.max_position_size,
                "max_total_exposure": config.max_total_exposure,
                "min_reward_risk": config.min_reward_risk,
            }
        )
        self.trading_guards = TradingGuards(self.risk_constitution)
        self.adaptive_memory = AdaptiveTradingMemory()
        self._strategy_weights: dict[str, float] = {}
        self.portfolio_brain = PortfolioBrain(
            stop_loss_pct=float(portfolio_cfg.get("smart_exit_stop_loss_pct", -0.025)),
            take_profit_pct=float(portfolio_cfg.get("profit_lock_take_pct", 0.04)),
            take_profit_fraction=float(portfolio_cfg.get("profit_lock_sell_fraction", 0.35)),
            rotation_min_alpha=float(portfolio_cfg.get("rotation_min_alpha", 70.0)),
            max_same_sector_positions=int(portfolio_cfg.get("max_same_sector_positions", 3)),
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
        self._strategy_weights = self.recovery.load_strategy_weights_from_checkpoint()
        self.recovery.restore_trading_guards(self.trading_guards)
        configs = configs or {}
        self._instruments: list[Instrument] = []
        universe_cfg = configs.get("universe", {})
        if universe_cfg.get("assets"):
            self._instruments = [
                Instrument(
                    symbol=str(item["symbol"]),
                    name=str(item.get("name", item["symbol"])),
                    sector=str(item.get("sector", "unknown")),
                )
                for item in universe_cfg["assets"]
            ]
        ai_settings = resolve_ai_settings(configs)
        self.llm_controls_trading = ai_settings.controls_trading
        self.llm_router = llm_router or build_llm_router(settings=ai_settings, configs=configs)
        self.trading_advisor = LLMTradingAdvisor(self.llm_router)
        self.ai_analyst = AIAnalyst(router=self.llm_router)
        self.ai_audit = AIAuditLog(storage)
        bus_dir = str(storage.root / "bus")
        self.market_analysis_pipeline = MarketAnalysisPipeline(configs, bus_dir=bus_dir) if configs.get("universe") else None
        universe_symbols = self.market_analysis_pipeline.universe_symbols if self.market_analysis_pipeline else None
        self.trade_engine = TradeDecisionEngine(
            portfolio_brain=self.portfolio_brain,
            risk_firewall=self.risk_firewall,
            trading_advisor=self.trading_advisor,
            llm_router=self.llm_router,
            llm_controls_trading=self.llm_controls_trading,
            ai_audit=self.ai_audit,
            config=config,
            execution=self.execution,
            turnover_governor=self.turnover_governor,
            stage_manager=self.stage_manager,
            trading_guards=self.trading_guards,
            scoring_tracker=self.scoring_tracker,
            universe_symbols=universe_symbols,
            instruments=self._instruments,
        )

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
        volatility_shock = False
        analysis_data_fresh = True

        try:
            market_snapshot = self.broker.get_market_data(cycle_id)
            market_snapshot = enrich_snapshot_with_iss_candles(market_snapshot)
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
            pre_trade_portfolio = portfolio
            opportunities, council_decisions, volatility_shock, analysis_data_fresh = self._run_market_analysis(
                market_snapshot,
                portfolio,
                cycle_id,
            )
            trade_decision, risk_report, trading_llm = self.trade_engine.decide(
                cycle_id=cycle_id,
                portfolio=portfolio,
                opportunities=opportunities,
                council_decisions=council_decisions,
                latest_prices=latest_prices,
                daily_drawdown=self._daily_drawdown,
                total_drawdown=self._total_drawdown,
                turnover_state=self.turnover_state,
                as_of=market_snapshot.timestamp,
                volatility_shock=volatility_shock,
                data_fresh=analysis_data_fresh,
                broker_ok=True,
                candles_by_symbol=market_snapshot.candles,
            )
            if risk_report.approved and trade_decision.symbol and trade_decision.quantity > 0:
                if trade_decision.action in {TradeAction.BUY, TradeAction.ADD}:
                    side = OrderSide.BUY
                elif trade_decision.action in {
                    TradeAction.SELL,
                    TradeAction.REDUCE,
                    TradeAction.CLOSE,
                    TradeAction.TAKE_PROFIT,
                }:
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
                    self._after_order(
                        pre_trade_portfolio,
                        council_decisions,
                        trade_decision,
                        order_result,
                        cycle_id,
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
        self.trading_guards.set_rule_violations(len(rule_check.violations))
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
            strategy_weights=self._strategy_weights,
            trading_guards=self.trading_guards,
        )
        if order_result is not None:
            logger.info(
                "Finished cycle %s: decision=%s order=%s %s x%s status=%s msg=%s",
                cycle_id,
                trade_decision.action,
                order_result.side,
                order_result.symbol,
                order_result.requested_quantity,
                order_result.status,
                (order_result.message or "")[:200],
            )
        else:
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
            if order_result.status in {OrderStatus.FAILED, OrderStatus.REJECTED}:
                self.trading_guards.record_failed_order()
            return
        if not order_result.avg_fill_price or not order_result.filled_quantity:
            return
        self.turnover_governor.state = self.turnover_state
        self.turnover_state = self.turnover_governor.update_from_order(order_result)
        self.wash_tracker.record(order_result)
        self.trading_guards.record_trade()

    def _apply_strategy_weights(self) -> None:
        if self.market_analysis_pipeline is not None and self._strategy_weights:
            self.market_analysis_pipeline.apply_strategy_weights(self._strategy_weights)

    def _update_strategy_memory(
        self,
        pre_portfolio: PortfolioState,
        council_decisions: List[CouncilDecision],
        decision: TradeDecision,
        order_result: OrderResult,
        cycle_id: str,
    ) -> None:
        if order_result.status not in {OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED}:
            return
        if not decision.symbol:
            return
        if decision.action in {TradeAction.BUY, TradeAction.ADD}:
            return
        position = next((p for p in pre_portfolio.positions if p.symbol == decision.symbol), None)
        if not position or position.avg_price <= 0 or not order_result.avg_fill_price:
            return
        pnl_pct = (float(order_result.avg_fill_price) - position.avg_price) / position.avg_price
        council = next((c for c in council_decisions if c.symbol == decision.symbol), None)
        signals = council.signals if council else []
        if not signals:
            return
        for signal in signals:
            old = self._strategy_weights.get(signal.strategy_name, 1.0)
            update = self.adaptive_memory.update_strategy_weight(
                cycle_id,
                signal.strategy_name,
                old,
                pnl_pct,
            )
            self._strategy_weights[signal.strategy_name] = float(update.new_value)

    def _after_order(
        self,
        pre_portfolio: PortfolioState,
        council_decisions: List[CouncilDecision],
        decision: TradeDecision,
        order_result: OrderResult,
        cycle_id: str,
    ) -> None:
        self._update_strategy_memory(pre_portfolio, council_decisions, decision, order_result, cycle_id)
        self._apply_strategy_weights()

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

    def _run_market_analysis(
        self,
        market_snapshot: MarketSnapshot,
        portfolio: PortfolioState,
        cycle_id: str,
    ) -> tuple[List[Opportunity], List[CouncilDecision], bool, bool]:
        self._apply_strategy_weights()
        if self.market_analysis_pipeline is not None:
            try:
                result = self.market_analysis_pipeline.process(
                    market_snapshot,
                    portfolio,
                    cycle_id=cycle_id,
                    export_bus=True,
                )
                data_fresh = "NO_DATA" not in ",".join(result.rejections)
                return (
                    result.opportunities,
                    result.council_decisions,
                    bool(result.volatility_shocks),
                    data_fresh,
                )
            except Exception as exc:
                logger.warning("Market analysis pipeline failed, using legacy scoring: %s", exc)
        opps, council = run_legacy_analysis(market_snapshot)
        return opps, council, False, True
